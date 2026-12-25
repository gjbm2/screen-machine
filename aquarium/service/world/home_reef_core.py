"""The home reef's own compiled loops (numba): what the shared parts do not have. The pump's jet and the slack water round an anemone's crown, over
flow.py's water; the anemones' fingers; the seahorses' reflexes, fins and hold; the shrimps' legs. The world that uses them: home_reef.py beside this file.

Fish, solids, touch and moving water are fins.py's, solids.py's and flow.py's. The fingers are not a swimming body: limp strands hinged at the root, carried by
the water, pushed aside by a fish, and the cost of that pushed back on the fish.
"""
from __future__ import annotations

import math
from typing import NamedTuple

import numba
import numpy as np

from aquarium.service.world import flow as FL
from aquarium.service.world import solids as SO
from aquarium.service.world import swim as W
from aquarium.service.world.fins import NS                # a fish's pieces from its snout to its tail; its fins come after them

HP = 8                                  # a seahorse's pieces: head, trunk (2), tail (3, the last its grip), and where its two side fins push
ROCK, CORAL, FAN, COLUMN = 0, 1, 2, 3   # `what` of a solid
LAG, RHO = W.LAG, W.RHO

fast = SO.fast_for(__file__, "flow.py", "solids.py", "swim.py", "fins.py")
own = numba.njit(cache=True, fastmath=True, error_model="numpy")      # what calls nothing outside this file (numba's own cache then knows when it has changed): the fingers


class Water(NamedTuple):
    calm: FL.F              # the drift and the slow eddies
    pump: FL.F              # the gusts
    jet: np.ndarray         # (tanks, 4) the jet's middle (height, depth in the tank's frame), how wide (0: the whole tank alike), the share far from it


class Crowns(NamedTuple):
    """Every anemone (A) and every finger (S strands of n points)."""
    tank: np.ndarray        # (A,)
    c: np.ndarray           # (A, 3) the middle of its disc
    lee: np.ndarray         # (A, 6) slack water over the stone: how high, how wide, how little is left; the way the disc faces
    grid: np.ndarray        # (A, x, y, z) finger pieces upstream of each cell, in line
    raw: np.ndarray
    grid_lo: np.ndarray
    cell: np.ndarray
    shelter: np.ndarray     # (A,) what share of the water's speed a piece upstream takes
    side: np.ndarray        # (A,) which side the water comes from
    open: np.ndarray        # (A,) 1 .. 0.65: drawn in
    hit: np.ndarray         # (A,) touched now by something that is no clownfish
    near: np.ndarray        # (A, 8) the solids its fingers can reach; -1: none
    glass_z: np.ndarray     # (A,)
    x: np.ndarray           # (S, n, 3) the fingers
    root: np.ndarray
    rest: np.ndarray
    L: np.ndarray           # (S,) a piece's length
    of: np.ndarray          # (S,) whose
    K: np.ndarray           # (S,) a joint's spring
    prof: np.ndarray        # (n - 1,) how it falls off toward the tip
    up: np.ndarray
    kink: np.ndarray
    A: np.ndarray           # what turning all beyond a joint costs in the water, by the square of the rate and by the rate
    B: np.ndarray
    kd: np.ndarray
    kl: np.ndarray
    e: np.ndarray           # (S, 2, 3) its own slow curl: across which ways, how fast, from where, how far
    cw: np.ndarray
    cp: np.ndarray
    ca: np.ndarray
    carry: np.ndarray       # (S, n - 1, 3) a passing fish's own water
    touch: np.ndarray       # (S, n - 1) a body presses on it now
    wat: np.ndarray
    free: np.ndarray        # (S, 3, 3) the open water at three places along it


class Fish(NamedTuple):
    """The stations of the fish that the fingers feel, as flat ellipsoids (F fish, NS each)."""
    first: np.ndarray       # (F,) its first piece
    reach: np.ndarray       # (F,) a ball round it
    friend: np.ndarray      # (F,) a clownfish: the anemone does not mind it
    half: np.ndarray        # (F * NS, 3) half its width, height and length there
    c: np.ndarray
    a: np.ndarray           # across, up, along
    u: np.ndarray
    t: np.ndarray
    v: np.ndarray
    was: np.ndarray
    push: np.ndarray        # (F * NS, 3) newtons: what the fingers cost it
    stung: np.ndarray       # (F,) one that is no clownfish touched them


# ---------------------------------------------------------------------------------------------------------------- the water

@own
def _clip(v, lo, hi):
    return lo if v < lo else hi if v > hi else v


@fast
def _free(x, y, z, t, k, H):
    """Tank k's water at a place of the world, with nothing in its way: flow.py's, its gusts narrowed to the pump's jet."""
    ux, uy, uz = FL.at(x, y, z, t, k, H.calm)
    live = False
    for g in range(H.pump.gust.shape[1]):
        live = live or 0.0 <= t - H.pump.gust[k, g, 0] < 12.0
    if live:
        jx, jy, jz = FL.at(x, y, z, t, k, H.pump)
        m = 1.0
        if H.jet[k, 2] > 0:                                                          # full along its middle, less the further off
            dy, dz = y - H.pump.origin[k, 1] - H.jet[k, 0], z - H.pump.origin[k, 2] - H.jet[k, 1]
            m = H.jet[k, 3] + (1 - H.jet[k, 3]) * math.exp(-(dy * dy + dz * dz) / H.jet[k, 2] ** 2)
        ux, uy, uz = ux + m * jx, uy + m * jy, uz + m * jz
    return ux, uy, uz


@own
def _slowed(x, y, z, k, N):
    """How much of the free water's speed is left at a place near an anemone: slow close to the rock and the disc, and slow behind fingers."""
    f = 1.0
    for a in range(N.c.shape[0]):
        if N.tank[a] != k:
            continue
        dx, dy, dz = x - N.c[a, 0], y - N.c[a, 1], z - N.c[a, 2]
        if dx * dx + dy * dy + dz * dz > .12:                                        # 35 cm off: nothing of it is felt
            continue
        up = dx * N.lee[a, 3] + dy * N.lee[a, 4] + dz * N.lee[a, 5]            # how far out from the disc, along the way it faces
        near = _clip((N.lee[a, 1] - math.sqrt(max(dx * dx + dy * dy + dz * dz - up * up, 0.0))) / (.238 * N.lee[a, 1]), 0.0, 1.0)
        if near > 0:
            slow = _clip(N.lee[a, 2] + (1 - N.lee[a, 2]) * up / N.lee[a, 0], N.lee[a, 2], 1.0)
            f *= 1 - near * (1 - slow)
        gx, gy, gz = (x - N.grid_lo[a, 0]) / N.cell[a] - .5, (y - N.grid_lo[a, 1]) / N.cell[a] - .5, (z - N.grid_lo[a, 2]) / N.cell[a] - .5
        nx, ny, nz = N.grid.shape[1], N.grid.shape[2], N.grid.shape[3]
        if gx < 0 or gy < 0 or gz < 0 or gx >= nx - 1 or gy >= ny - 1 or gz >= nz - 1:
            continue
        i, j, l = int(gx), int(gy), int(gz)
        u, v, w = gx - i, gy - j, gz - l
        c = 0.0
        for a0 in range(2):
            for b0 in range(2):
                for c0 in range(2):
                    c += N.grid[a, i + a0, j + b0, l + c0] * (u if a0 else 1 - u) * (v if b0 else 1 - v) * (w if c0 else 1 - w)
        f *= math.exp(-N.shelter[a] * c)
    return f


@own
def _shelter(N, mix):
    """Count the finger pieces into each anemone's cells, each by how squarely it stands across the flow (one that lies along it shelters
    nothing: so a crown that bends lets the water through and combs flat), and from that how many stand upstream of each cell, in line. Evened out over
    time (`mix`), so that a piece crossing from cell to cell changes nothing at a stroke."""
    x, of, grid, raw, grid_lo, cell, side = N.x, N.of, N.grid, N.raw, N.grid_lo, N.cell, N.side
    raw[:] = 0.0
    nx, ny, nz = grid.shape[1], grid.shape[2], grid.shape[3]
    for s in range(x.shape[0]):
        a = of[s]
        for j in range(1, x.shape[1]):
            gx, gy, gz = (x[s, j, 0] - grid_lo[a, 0]) / cell[a] - .5, (x[s, j, 1] - grid_lo[a, 1]) / cell[a] - .5, (x[s, j, 2] - grid_lo[a, 2]) / cell[a] - .5
            if gx < 0 or gy < 0 or gz < 0 or gx >= nx - 1 or gy >= ny - 1 or gz >= nz - 1:
                continue
            i, jj, l = int(gx), int(gy), int(gz)
            u, v, w = gx - i, gy - jj, gz - l
            dx, dy, dz = x[s, j, 0] - x[s, j - 1, 0], x[s, j, 1] - x[s, j - 1, 1], x[s, j, 2] - x[s, j - 1, 2]
            across = math.sqrt((dy * dy + dz * dz) / max(dx * dx + dy * dy + dz * dz, 1e-12))
            for a0 in range(2):
                for b0 in range(2):
                    for c0 in range(2):
                        raw[a, i + a0, jj + b0, l + c0] += across * (u if a0 else 1 - u) * (v if b0 else 1 - v) * (w if c0 else 1 - w)
    for a in range(grid.shape[0]):
        for j in range(ny):
            for l in range(nz):
                run = 0.0
                if side[a] >= 0:                         # the water comes from -x
                    for i in range(nx):
                        here = raw[a, i, j, l]
                        raw[a, i, j, l] = run + .5 * here
                        run += here
                else:
                    for i in range(nx - 1, -1, -1):
                        here = raw[a, i, j, l]
                        raw[a, i, j, l] = run + .5 * here
                        run += here
        for i in range(nx):
            for j in range(ny):
                for l in range(nz):
                    grid[a, i, j, l] += (raw[a, i, j, l] - grid[a, i, j, l]) * mix

@fast
def places(P, t, tank, H, N, out):
    """The water at some places (n, 3), each in its own tank, slack behind and under a crown."""
    for e in range(P.shape[0]):
        ux, uy, uz = _free(P[e, 0], P[e, 1], P[e, 2], t, tank[e], H)
        f = _slowed(P[e, 0], P[e, 1], P[e, 2], tank[e], N)
        out[e, 0], out[e, 1], out[e, 2] = ux * f, uy * f, uz * f


@fast
def pieces(owner, tank, X, R, r, t, H, N, out):
    """The same at every piece of every body."""
    for e in range(owner.shape[0]):
        o = owner[e]
        x = X[o, 0] + R[o, 0, 0] * r[e, 0] + R[o, 0, 1] * r[e, 1] + R[o, 0, 2] * r[e, 2]
        y = X[o, 1] + R[o, 1, 0] * r[e, 0] + R[o, 1, 1] * r[e, 1] + R[o, 1, 2] * r[e, 2]
        z = X[o, 2] + R[o, 2, 0] * r[e, 0] + R[o, 2, 1] * r[e, 1] + R[o, 2, 2] * r[e, 2]
        ux, uy, uz = _free(x, y, z, t, tank[o], H)
        f = _slowed(x, y, z, tank[o], N)
        out[e, 0], out[e, 1], out[e, 2] = ux * f, uy * f, uz * f


# ---------------------------------------------------------------------------------------------------------------- the fingers

@own
def stations(dt, first, X, R, pr, pt, pn, pb, B):
    """Where the fish's stations are, how they lie and how fast each moves."""
    for b in range(B.first.shape[0]):
        for q in range(NS):
            e, c = B.first[b] + q, b * NS + q
            for i in range(3):
                B.c[c, i] = X[b, i] + R[b, i, 0] * pr[e, 0] + R[b, i, 1] * pr[e, 1] + R[b, i, 2] * pr[e, 2]
                B.a[c, i] = R[b, i, 0] * pn[e, 0] + R[b, i, 1] * pn[e, 1] + R[b, i, 2] * pn[e, 2]
                B.u[c, i] = R[b, i, 0] * pb[e, 0] + R[b, i, 1] * pb[e, 1] + R[b, i, 2] * pb[e, 2]
                B.t[c, i] = R[b, i, 0] * pt[e, 0] + R[b, i, 1] * pt[e, 1] + R[b, i, 2] * pt[e, 2]
                B.v[c, i] = 0.0 if first else (B.c[c, i] - B.was[c, i]) / dt
                B.was[c, i] = B.c[c, i]


@fast
def cost(B, push):
    """What the fingers cost the fish, onto its pieces."""
    for b in range(B.first.shape[0]):
        for q in range(NS):
            for i in range(3):
                push[B.first[b] + q, i] += B.push[b * NS + q, i]


@fast
def at_fingers(t, tick, N, H):
    """The open water at three places along a finger (its pieces take it from those), a sixth of the fingers each tick: it changes over tenths of a second.
    And which side it comes from at each crown."""
    for a in range(N.c.shape[0]):
        ux, uy, uz = _free(N.c[a, 0], N.c[a, 1] + .06, N.c[a, 2], t, N.tank[a], H)
        if abs(ux) > .004:
            N.side[a] = 1.0 if ux > 0 else -1.0
    for s in range(N.x.shape[0]):
        if tick >= 0 and (s + tick) % 6:
            continue
        for q in range(3):
            j = 2 + 3 * q
            N.free[s, q, 0], N.free[s, q, 1], N.free[s, q, 2] = _free(N.x[s, j, 0], N.x[s, j, 1], N.x[s, j, 2], t, N.tank[N.of[s]], H)


@own
def fingers(dt, t, tick, N, B, fX, sol_c, sol_r, stick):
    """One step of every finger of every anemone (the motion stage's Anemone.step, strand by strand). `B.push` gets what the fingers cost each fish."""
    x, root, rest, L0, open_, of, K, prof, up, kink, A_, B_, kd, kl = N.x, N.root, N.rest, N.L, N.open, N.of, N.K, N.prof, N.up, N.kink, N.A, N.B, N.kd, N.kl
    ev, cw, cp, ca, carry, touch, hit, near, glass_z, wat, nem_k, nem_c = N.e, N.cw, N.cp, N.ca, N.carry, N.touch, N.hit, N.near, N.glass_z, N.wat, N.tank, N.c
    fc, fa, fu, ft, fhalf, fv, freach, fpush, stung = B.c, B.a, B.u, B.t, B.half, B.v, B.reach, B.push, B.stung
    if x.shape[0] == 0:
        return
    fpush[:] = 0.0
    stung[:] = False
    S, n = x.shape[0], x.shape[1]
    dh, ov, fr = np.zeros((n - 1, 3)), np.zeros((n - 1, 3)), np.zeros((3, 3))
    over = 1 / (sol_r + .003)                                           # one over each solid's half sizes, a finger's own thickness allowed
    nb = fc.shape[0] // NS                                              # the rowers: each has NS stations, one after another
    close = np.zeros((hit.shape[0], nb), np.bool_)
    for a in range(hit.shape[0]):
        hit[a] = 0.0
        for b in range(nb):                                             # which fish are anywhere near this crown
            dx, dy, dz = fX[b, 0] - nem_c[a, 0], fX[b, 1] - nem_c[a, 1], fX[b, 2] - nem_c[a, 2]
            close[a, b] = dx * dx + dy * dy + dz * dz < (freach[b] + .30) ** 2
    for s in range(S):
        a = of[s]
        k = nem_k[a]
        Ls = L0[s] * open_[a]
        cx = cy = cz = 0.0
        for qi in range(2):                                              # each finger's own slow curl
            g = math.sin(cw[s, qi] * t + cp[s, qi]) * ca[s, qi]
            cx += g * ev[s, qi, 0]
            cy += g * ev[s, qi, 1]
            cz += g * ev[s, qi, 2]
        cx, cy, cz = cx + up[s, 0], cy + up[s, 1], cz + up[s, 2]
        for j in range(n - 1):
            dx, dy, dz = x[s, j + 1, 0] - x[s, j, 0], x[s, j + 1, 1] - x[s, j, 1], x[s, j + 1, 2] - x[s, j, 2]
            m = max(math.sqrt(dx * dx + dy * dy + dz * dz), 1e-12)
            dh[j, 0], dh[j, 1], dh[j, 2] = dx / m, dy / m, dz / m
        Wx = Wy = Wz = Qx = Qy = Qz = 0.0
        for j in range(n - 1):
            if j == 0:
                ix, iy, iz = rest[s, 0], rest[s, 1], rest[s, 2]
            else:
                ix, iy, iz = dh[j - 1, 0], dh[j - 1, 1], dh[j - 1, 2]
            wx, wy, wz = ix + cx + kink[s, j, 0], iy + cy + kink[s, j, 1], iz + cz + kink[s, j, 2]
            m = max(math.sqrt(wx * wx + wy * wy + wz * wz), 1e-12)
            wx, wy, wz = wx / m, wy / m, wz / m
            ax, ay, az = dh[j, 1] * wz - dh[j, 2] * wy, dh[j, 2] * wx - dh[j, 0] * wz, dh[j, 0] * wy - dh[j, 1] * wx
            sn = math.sqrt(ax * ax + ay * ay + az * az)
            th = math.atan2(sn, dh[j, 0] * wx + dh[j, 1] * wy + dh[j, 2] * wz)
            C = K[s] * prof[j] * th                                     # the joint's spring
            om = (-B_[s, j] + math.sqrt(B_[s, j] ** 2 + 4 * A_[s, j] * C)) / (2 * A_[s, j])      # how fast it can turn what is beyond it through the water
            om = min(om, .5 * th / dt) / max(sn, 1e-9)
            ox, oy, oz = ax * om, ay * om, az * om
            Wx, Wy, Wz = Wx + ox, Wy + oy, Wz + oz
            Qx += oy * x[s, j, 2] - oz * x[s, j, 1]
            Qy += oz * x[s, j, 0] - ox * x[s, j, 2]
            Qz += ox * x[s, j, 1] - oy * x[s, j, 0]
            px, py, pz = x[s, j + 1, 0], x[s, j + 1, 1], x[s, j + 1, 2]
            ov[j, 0], ov[j, 1], ov[j, 2] = Wy * pz - Wz * py - Qx, Wz * px - Wx * pz - Qy, Wx * py - Wy * px - Qz
        if tick < 0 or (s + tick) % 6 == 0:                                                   # the water, once a tick: the free water at three places of the finger and
            for q in range(3):                                          # between them by halves, then how much each piece's own place leaves of it
                for i in range(3):
                    fr[q, i] = N.free[s, q, i]
            for j in range(n - 1):
                q = _clip((j - 1) / 3.0, 0.0, 1.999)
                i0 = int(q)
                f = _slowed(x[s, j + 1, 0], x[s, j + 1, 1], x[s, j + 1, 2], k, N)
                for i in range(3):
                    wat[s, j, i] = (fr[i0, i] * (1 - q + i0) + fr[i0 + 1, i] * (q - i0)) * f
        for j in range(n - 1):
            px, py, pz = x[s, j + 1, 0], x[s, j + 1, 1], x[s, j + 1, 2]
            ux, uy, uz = wat[s, j, 0], wat[s, j, 1], wat[s, j, 2]
            x[s, j + 1, 0] = px + (ux + carry[s, j, 0] + ov[j, 0]) * dt
            x[s, j + 1, 1] = py + (uy + carry[s, j, 1] + ov[j, 1]) * dt
            x[s, j + 1, 2] = pz + (uz + carry[s, j, 2] + ov[j, 2]) * dt
        for sweep in range(3):                                          # the pieces keep their lengths; a pull is shared both ways
            for j in range(1, n):
                dx, dy, dz = x[s, j, 0] - x[s, j - 1, 0], x[s, j, 1] - x[s, j - 1, 1], x[s, j, 2] - x[s, j - 1, 2]
                far = max(math.sqrt(dx * dx + dy * dy + dz * dz), 1e-9)
                g = (far - Ls) / far
                if j == 1 or sweep == 2:
                    x[s, j, 0] -= dx * g
                    x[s, j, 1] -= dy * g
                    x[s, j, 2] -= dz * g
                else:
                    x[s, j - 1, 0] += .5 * dx * g
                    x[s, j - 1, 1] += .5 * dy * g
                    x[s, j - 1, 2] += .5 * dz * g
                    x[s, j, 0] -= .5 * dx * g
                    x[s, j, 1] -= .5 * dy * g
                    x[s, j, 2] -= .5 * dz * g
        for j in range(n - 1):                                          # the finger as it lies now: what a body pushes it across
            dx, dy, dz = x[s, j + 1, 0] - x[s, j, 0], x[s, j + 1, 1] - x[s, j, 1], x[s, j + 1, 2] - x[s, j, 2]
            m = max(math.sqrt(dx * dx + dy * dy + dz * dz), 1e-12)
            dh[j, 0], dh[j, 1], dh[j, 2] = dx / m, dy / m, dz / m
        for j in range(n - 1):
            px, py, pz = x[s, j + 1, 0], x[s, j + 1, 1], x[s, j + 1, 2]
            deep = 0.0                                                  # out of the rock and its own column
            for c in range(near.shape[1]):
                mi = near[a, c]
                if mi < 0:
                    break
                sx, sy, sz = over[mi, 0], over[mi, 1], over[mi, 2]
                rx, ry, rz = (px - sol_c[mi, 0]) * sx, (py - sol_c[mi, 1]) * sy, (pz - sol_c[mi, 2]) * sz
                q = rx * rx + ry * ry + rz * rz
                if q < 1:
                    d = (1 - math.sqrt(q)) / max(sx, sy, sz)
                    if d > deep:
                        gx, gy, gz = rx * sx, ry * sy, rz * sz
                        g = max(math.sqrt(gx * gx + gy * gy + gz * gz), 1e-12)
                        deep, ox, oy, oz = d, gx / g, gy / g, gz / g
            if deep > 0:
                px, py, pz = px + ox * deep, py + oy * deep, pz + oz * deep
            if pz > glass_z[a]:                                         # and off the glass
                pz = glass_z[a]
            carry[s, j, 0] = carry[s, j, 1] = carry[s, j, 2] = 0.0
            touch[s, j] = False
            # a fish's body: the nearest station of any fish close by
            best, kb = 9.0, -1
            q0 = q1 = q2 = 0.0
            for b in range(nb):
                if not close[a, b]:
                    continue
                ddx, ddy, ddz = px - fX[b, 0], py - fX[b, 1], pz - fX[b, 2]
                if ddx * ddx + ddy * ddy + ddz * ddz > freach[b] * freach[b]:
                    continue
                for c in range(b * NS, (b + 1) * NS):
                    rx, ry, rz = px - fc[c, 0], py - fc[c, 1], pz - fc[c, 2]
                    e0 = (rx * fa[c, 0] + ry * fa[c, 1] + rz * fa[c, 2]) / fhalf[c, 0]
                    e1 = (rx * fu[c, 0] + ry * fu[c, 1] + rz * fu[c, 2]) / fhalf[c, 1]
                    e2 = (rx * ft[c, 0] + ry * ft[c, 1] + rz * ft[c, 2]) / fhalf[c, 2]
                    q = math.sqrt(e0 * e0 + e1 * e1 + e2 * e2)
                    if q < best:
                        best, kb, q0, q1, q2 = q, c, e0, e1, e2
            if kb >= 0 and best < 2.0:
                c = kb
                gx = q0 / fhalf[c, 0] * fa[c, 0] + q1 / fhalf[c, 1] * fu[c, 0] + q2 / fhalf[c, 2] * ft[c, 0]
                gy = q0 / fhalf[c, 0] * fa[c, 1] + q1 / fhalf[c, 1] * fu[c, 1] + q2 / fhalf[c, 2] * ft[c, 1]
                gz = q0 / fhalf[c, 0] * fa[c, 2] + q1 / fhalf[c, 1] * fu[c, 2] + q2 / fhalf[c, 2] * ft[c, 2]
                if best < 1.0:
                    # a finger cannot give along its own length, only sideways: out through the body's skin across the finger, and where the
                    # skin faces along the finger (a fish coming down on a finger's tip) round the nearer flank
                    alx, aly, alz = dh[j, 0], dh[j, 1], dh[j, 2]
                    g = max(math.sqrt(gx * gx + gy * gy + gz * gz), 1e-12)
                    hx, hy, hz = gx / g, gy / g, gz / g
                    d = hx * alx + hy * aly + hz * alz
                    sx, sy, sz = hx - d * alx, hy - d * aly, hz - d * alz
                    if math.sqrt(sx * sx + sy * sy + sz * sz) < .4:
                        sg = 1.0 if q0 >= 0 else -1.0
                        sx, sy, sz = sg * fa[c, 0], sg * fa[c, 1], sg * fa[c, 2]
                        d = sx * alx + sy * aly + sz * alz
                        sx, sy, sz = sx - d * alx, sy - d * aly, sz - d * alz
                        if math.sqrt(sx * sx + sy * sy + sz * sz) < .3:
                            sx, sy, sz = fu[c, 0], fu[c, 1], fu[c, 2]
                    m = max(math.sqrt(sx * sx + sy * sy + sz * sz), 1e-12)
                    sx, sy, sz = sx / m, sy / m, sz / m
                    rise = (gx * sx + gy * sy + gz * sz) / max(best, 1e-6)       # how fast it leaves, going that way
                    mv = min((1 - best) / max(rise, 1e-6), .008)
                    px, py, pz = px + sx * mv, py + sy * mv, pz + sz * mv
                    # what that shove costs in the water comes back on the fish
                    spd = mv / dt
                    v = min(spd, .15)
                    cost = (kd[s] * v + kl[s]) * v
                    fpush[c, 0] -= cost * sx
                    fpush[c, 1] -= cost * sy
                    fpush[c, 2] -= cost * sz
                    touch[s, j] = True
                    if not B.friend[c // NS]:
                        hit[a] += 1.0
                        stung[c // NS] = True
                share = stick * _clip(2.0 - best, 0.0, 1.0)             # the water at a fish's skin goes with the fish, less with distance
                carry[s, j, 0] = share * (fv[c, 0] - wat[s, j, 0])
                carry[s, j, 1] = share * (fv[c, 1] - wat[s, j, 1])
                carry[s, j, 2] = share * (fv[c, 2] - wat[s, j, 2])
            x[s, j + 1, 0], x[s, j + 1, 1], x[s, j + 1, 2] = px, py, pz
        for j in range(1, n):                                           # lengths exact again, from the root out
            dx, dy, dz = x[s, j, 0] - x[s, j - 1, 0], x[s, j, 1] - x[s, j - 1, 1], x[s, j, 2] - x[s, j - 1, 2]
            g = Ls / max(math.sqrt(dx * dx + dy * dy + dz * dz), 1e-9)
            x[s, j, 0], x[s, j, 1], x[s, j, 2] = x[s, j - 1, 0] + dx * g, x[s, j - 1, 1] + dy * g, x[s, j - 1, 2] + dz * g


# ---------------------------------------------------------------------------------------------------------------- the seahorses

@own
def for_shader(x, out):
    """The fingers' points as the SHAPE message has them: a row for each point along a finger, Unreal's axes, cm."""
    for s in range(x.shape[0]):
        for j in range(x.shape[1]):
            out[j, s, 0], out[j, s, 1], out[j, s, 2] = -100 * x[s, j, 2], 100 * x[s, j, 0], 100 * x[s, j, 1]


@fast
def horses(dt, X, R, xi, pr, first_piece, hk, grip, perch, target, wish, lean, yawf, effort, phase, push, felt_h, tank, H, t):
    """Each seahorse's reflexes and what its fins and its hold put on its body. hk[h]: thrust number (half rho C area), the fin's wave speed,
    the side fins' most push, the hold's spring and damper, how far the side fins sit apart, how near a perch it takes hold, fin beats a second,
    the tail's couple for its lean (newton metres a radian) and its damper."""
    late = min(dt / LAG, 1.0)
    for h in range(grip.shape[0]):
        b = h
        e0 = first_piece[b]
        fx, fy, fz = -R[b, 0, 2], -R[b, 1, 2], -R[b, 2, 2]
        yaw = math.atan2(fx, -fz)
        yawf[h] += (-xi[b, 4] - yawf[h]) * late                          # its turning to the right, felt a little late
        tipx = X[b, 0] + R[b, 0, 0] * pr[e0 + 5, 0] + R[b, 0, 1] * pr[e0 + 5, 1] + R[b, 0, 2] * pr[e0 + 5, 2]
        tipy = X[b, 1] + R[b, 1, 0] * pr[e0 + 5, 0] + R[b, 1, 1] * pr[e0 + 5, 1] + R[b, 1, 2] * pr[e0 + 5, 2]
        tipz = X[b, 2] + R[b, 2, 0] * pr[e0 + 5, 0] + R[b, 2, 1] * pr[e0 + 5, 1] + R[b, 2, 2] * pr[e0 + 5, 2]
        k = tank[b]
        ux, uy, uz = _free(X[b, 0], X[b, 1], X[b, 2], t, k, H)
        felt_h[h, 0], felt_h[h, 1], felt_h[h, 2] = ux, uy, uz
        if grip[h] > .5:                                                 # holding on: it turns on its hold to look where it wishes
            err = wish[h] - yaw
            err = (err + math.pi) % (2 * math.pi) - math.pi
            e_yaw = _clip(1.5 * err - 1.0 * yawf[h], -1.0, 1.0) * .5
            fin, e_up = 0.0, 0.0
            rx, ry, rz = tipx - X[b, 0], tipy - X[b, 1], tipz - X[b, 2]
            vx = xi[b, 0] + xi[b, 4] * rz - xi[b, 5] * ry                # the tail tip's own velocity
            vy = xi[b, 1] + xi[b, 5] * rx - xi[b, 3] * rz
            vz = xi[b, 2] + xi[b, 3] * ry - xi[b, 4] * rx
            push[e0 + 5, 0] += hk[h, 3] * (perch[h, 0] - tipx) - hk[h, 4] * vx
            push[e0 + 5, 1] += hk[h, 3] * (perch[h, 1] - tipy) - hk[h, 4] * vy
            push[e0 + 5, 2] += hk[h, 3] * (perch[h, 2] - tipz) - hk[h, 4] * vz
            # the tail wrapped round the perch is a muscle, not a string: it holds the body out at the lean it wants (lean[h]: forward over
            # its face, and aside, radians), against its own upright buoyancy and the water. A couple through the hold: a push at the head
            # and its opposite at the tail's tip
            hn = max(math.sqrt(fx * fx + fz * fz), 1e-9)
            gx, gz = fx / hn, fz / hn                                    # its face, level
            sx, sz = -gz, gx                                             # level, at right angles to it
            cp_, sp_, cr_, sr_ = math.cos(lean[h, 0]), math.sin(lean[h, 0]), math.cos(lean[h, 1]), math.sin(lean[h, 1])
            wx, wy, wz = sp_ * gx + cp_ * sr_ * sx, cp_ * cr_, sp_ * gz + cp_ * sr_ * sz
            bx_, by_, bz_ = R[b, 0, 1], R[b, 1, 1], R[b, 2, 1]
            ax, ay, az = by_ * wz - bz_ * wy, bz_ * wx - bx_ * wz, bx_ * wy - by_ * wx
            sn = math.sqrt(ax * ax + ay * ay + az * az)
            th = math.atan2(sn, bx_ * wx + by_ * wy + bz_ * wz)
            g = hk[h, 8] * th / max(sn, 1e-9)
            om_u = xi[b, 3] * bx_ + xi[b, 4] * by_ + xi[b, 5] * bz_             # its turning, less what is about its own length (the side fins see to that)
            tx_ = g * ax - hk[h, 9] * (xi[b, 3] - om_u * bx_)
            ty_ = g * ay - hk[h, 9] * (xi[b, 4] - om_u * by_)
            tz_ = g * az - hk[h, 9] * (xi[b, 5] - om_u * bz_)
            hx_ = X[b, 0] + R[b, 0, 0] * pr[e0, 0] + R[b, 0, 1] * pr[e0, 1] + R[b, 0, 2] * pr[e0, 2] - tipx
            hy_ = X[b, 1] + R[b, 1, 0] * pr[e0, 0] + R[b, 1, 1] * pr[e0, 1] + R[b, 1, 2] * pr[e0, 2] - tipy
            hz_ = X[b, 2] + R[b, 2, 0] * pr[e0, 0] + R[b, 2, 1] * pr[e0, 1] + R[b, 2, 2] * pr[e0, 2] - tipz
            d2 = max(hx_ * hx_ + hy_ * hy_ + hz_ * hz_, 1e-9)
            px_, py_, pz_ = (ty_ * hz_ - tz_ * hy_) / d2, (tz_ * hx_ - tx_ * hz_) / d2, (tx_ * hy_ - ty_ * hx_) / d2
            push[e0, 0] += px_
            push[e0, 1] += py_
            push[e0, 2] += pz_
            push[e0 + 5, 0] -= px_
            push[e0 + 5, 1] -= py_
            push[e0 + 5, 2] -= pz_
        else:                                                            # swimming, upright: toward where its tail will take hold
            tx, ty, tz = target[h, 0] - tipx, target[h, 1] - tipy, target[h, 2] - tipz
            level = math.sqrt(tx * tx + tz * tz)
            err = math.atan2(tx, -tz) - yaw
            err = (err + math.pi) % (2 * math.pi) - math.pi
            if level < .03:
                err = 0.0
            e_yaw = _clip(2.0 * err - 1.2 * yawf[h], -1.0, 1.0)
            fin = _clip(level / .06, 0.0, 1.0) * max(math.cos(err), 0.0) ** 2
            e_up = _clip(ty / .03 - xi[b, 1] / .015, -1.0, 1.0)
            if level * level + ty * ty < hk[h, 6] * hk[h, 6]:
                grip[h] = 1.0
                perch[h, 0], perch[h, 1], perch[h, 2] = target[h, 0], target[h, 1], target[h, 2]
        # the back fin: it throws water back at its wave's speed; the push is the momentum it gives that water
        u = (xi[b, 0] - ux) * fx + (xi[b, 1] - uy) * fy + (xi[b, 2] - uz) * fz
        slip = hk[h, 1] - u
        thrust = hk[h, 0] * slip * abs(slip) * fin
        push[e0 + 2, 0] += thrust * fx
        push[e0 + 2, 1] += thrust * fy
        push[e0 + 2, 2] += thrust * fz
        # the two side fins by the head: one pushes forward and the other back to turn it; both up or down to raise or lower it
        f = hk[h, 2]
        push[e0 + 6, 0] += e_yaw * f * fx
        push[e0 + 6, 2] += e_yaw * f * fz
        push[e0 + 7, 0] -= e_yaw * f * fx
        push[e0 + 7, 2] -= e_yaw * f * fz
        push[e0 + 6, 1] += e_up * f
        push[e0 + 7, 1] += e_up * f
        effort[h, 0], effort[h, 1], effort[h, 2] = fin, e_yaw, e_up
        phase[h, 0] += hk[h, 7] * dt * (fin > .02)
        phase[h, 1] += 12.0 * dt * min(abs(e_yaw) + abs(e_up) + .15, 1.0)


# ---------------------------------------------------------------------------------------------------------------- the walkers

@fast
def walk(dt, t, pos, on, head, vel, goal, walking, wk, gait, normal, hold, tank, S_, H):
    """Each shrimp on the rock or the sand: its legs push it toward its goal, the water's drag resists, its feet hold against the water up to a
    grip. `on`: the solid it stands on, or -1 for the sand. wk[i]: walking speed, the time its legs take to bring it to speed, body lengths a
    stride, its grip (newtons), its length."""
    sol_c, sol_r = S_.c, S_.r
    for i in range(pos.shape[0]):
        k = tank[i]
        px, py, pz = pos[i, 0], pos[i, 1], pos[i, 2]
        if on[i] < 0:
            sand, sx, sz = SO._bed(px, pz, k, S_)
            nx, ny, nz = -sx, 1.0, -sz
        else:
            m = on[i]
            nx, ny, nz = (px - sol_c[m, 0]) / sol_r[m, 0] ** 2, (py - sol_c[m, 1]) / sol_r[m, 1] ** 2, (pz - sol_c[m, 2]) / sol_r[m, 2] ** 2
        g = max(math.sqrt(nx * nx + ny * ny + nz * nz), 1e-12)
        nx, ny, nz = nx / g, ny / g, nz / g
        q = min(dt / .15, 1.0)                                           # the slope under it, evened out: no snap where two rocks meet
        normal[i, 0] += (nx - normal[i, 0]) * q
        normal[i, 1] += (ny - normal[i, 1]) * q
        normal[i, 2] += (nz - normal[i, 2]) * q
        dx, dy, dz = goal[i, 0] - px, goal[i, 1] - py, goal[i, 2] - pz
        d = dx * nx + dy * ny + dz * nz
        dx, dy, dz = dx - d * nx, dy - d * ny, dz - d * nz
        dist = math.sqrt(dx * dx + dy * dy + dz * dz)
        want = 0.0
        if walking[i] and dist > .004:
            wx, wy, wz = dx / dist, dy / dist, dz / dist
            turn = min(3.0 * dt, 1.0)                                    # its legs turn it toward where it is going
            hx, hy, hz = head[i, 0] + (wx - head[i, 0]) * turn, head[i, 1] + (wy - head[i, 1]) * turn, head[i, 2] + (wz - head[i, 2]) * turn
            facing = max(hx * wx + hy * wy + hz * wz, 0.0)
            want = wk[i, 0] * _clip(dist / .01, .2, 1.0) * facing
        else:
            hx, hy, hz = head[i, 0], head[i, 1], head[i, 2]
            if walking[i]:
                walking[i] = False
        d = hx * nx + hy * ny + hz * nz
        hx, hy, hz = hx - d * nx, hy - d * ny, hz - d * nz
        g = math.sqrt(hx * hx + hy * hy + hz * hz)
        if g < 1e-6:
            hx, hy, hz, g = 1.0, 0.0, 0.0, 1.0
        hx, hy, hz = hx / g, hy / g, hz / g
        head[i, 0], head[i, 1], head[i, 2] = hx, hy, hz
        # the water on its body, a little above the rock where it is slower
        ux, uy, uz = _free(px, py, pz, t, k, H)
        Lb = wk[i, 4]
        mass = 1100.0 * Lb * (.13 * Lb) ** 2 * 2.0                       # its own and the water it moves with it
        rx, ry, rz = .4 * ux - vel[i, 0], .4 * uy - vel[i, 1], .4 * uz - vel[i, 2]
        d = rx * nx + ry * ny + rz * nz
        rx, ry, rz = rx - d * nx, ry - d * ny, rz - d * nz
        sp_ = math.sqrt(rx * rx + ry * ry + rz * rz)
        drag = .5 * RHO * 1.0 * (Lb * .3 * Lb) * sp_                    # newtons per (m/s)
        fx, fy, fz = drag * rx, drag * ry, drag * rz
        hold[i] = drag * sp_
        if want == 0.0 and drag * sp_ < wk[i, 3]:                        # standing: its feet hold
            vel[i, 0] *= max(1 - dt / .05, 0.0)
            vel[i, 1] *= max(1 - dt / .05, 0.0)
            vel[i, 2] *= max(1 - dt / .05, 0.0)
        else:
            along = vel[i, 0] * hx + vel[i, 1] * hy + vel[i, 2] * hz
            legs = (want - along) / wk[i, 1]                             # what its legs add, metres a second squared, along the way it faces
            side_x, side_y, side_z = vel[i, 0] - along * hx, vel[i, 1] - along * hy, vel[i, 2] - along * hz
            vel[i, 0] += (legs * hx - side_x / wk[i, 1] + fx / mass) * dt
            vel[i, 1] += (legs * hy - side_y / wk[i, 1] + fy / mass) * dt
            vel[i, 2] += (legs * hz - side_z / wk[i, 1] + fz / mass) * dt
        d = vel[i, 0] * nx + vel[i, 1] * ny + vel[i, 2] * nz
        vel[i, 0], vel[i, 1], vel[i, 2] = vel[i, 0] - d * nx, vel[i, 1] - d * ny, vel[i, 2] - d * nz
        px, py, pz = px + vel[i, 0] * dt, py + vel[i, 1] * dt, pz + vel[i, 2] * dt
        gait[i] += math.sqrt(vel[i, 0] ** 2 + vel[i, 1] ** 2 + vel[i, 2] ** 2) * dt / (wk[i, 2] * Lb)
        # back onto what it stands on; onto another rock, or the sand, where it has walked on to one
        px = _clip(px, S_.box[k, 0] + .02, S_.box[k, 1] - .02)
        pz = _clip(pz, S_.box[k, 4] + .02, S_.box[k, 5] - .02)
        floor = SO.floor(px, pz, k, S_)
        if on[i] >= 0:
            m = on[i]
            ex, ey, ez = (px - sol_c[m, 0]) / sol_r[m, 0], (py - sol_c[m, 1]) / sol_r[m, 1], (pz - sol_c[m, 2]) / sol_r[m, 2]
            g = max(math.sqrt(ex * ex + ey * ey + ez * ez), 1e-12)
            px, py, pz = sol_c[m, 0] + sol_r[m, 0] * ex / g, sol_c[m, 1] + sol_r[m, 1] * ey / g, sol_c[m, 2] + sol_r[m, 2] * ez / g
            if py < floor:
                on[i] = -1
                py = floor
        else:
            py = floor
        deepest, to = .03, -1
        for m in range(sol_c.shape[0]):                                  # walked into another rock: it climbs on
            if S_.room[m] != k or S_.what[m] != ROCK or m == on[i]:
                continue
            ex, ey, ez = (px - sol_c[m, 0]) / sol_r[m, 0], (py - sol_c[m, 1]) / sol_r[m, 1], (pz - sol_c[m, 2]) / sol_r[m, 2]
            g = math.sqrt(ex * ex + ey * ey + ez * ez)
            if 1 - g > deepest:
                deepest, to = 1 - g, m
        if to >= 0:
            on[i] = to
            ex, ey, ez = (px - sol_c[to, 0]) / sol_r[to, 0], (py - sol_c[to, 1]) / sol_r[to, 1], (pz - sol_c[to, 2]) / sol_r[to, 2]
            g = max(math.sqrt(ex * ex + ey * ey + ez * ez), 1e-12)
            px, py, pz = sol_c[to, 0] + sol_r[to, 0] * ex / g, sol_c[to, 1] + sol_r[to, 1] * ey / g, sol_c[to, 2] + sol_r[to, 2] * ez / g
            if py < floor:
                py = floor
        pos[i, 0], pos[i, 1], pos[i, 2] = px, py, pz
