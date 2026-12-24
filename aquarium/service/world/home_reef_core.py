"""The home reef's compiled loops (numba): the water, the solids, the rowing fish's reflexes and fins, the anemones' fingers, the walls, the seahorses'
fins and holds, the shrimps' legs. The world that uses them, its animals' urges and what every number means: home_reef.py beside this file.

They stand apart so that a change to a habit does not compile them again (about a minute the first time after a change here; kept in __pycache__).
"""
from __future__ import annotations

import math

import numpy as np
from numba import njit

from aquarium.service.world import swim as W

STA = W.Spine.GRID[::4]                 # a rower's stations along its spine
NS = len(STA)
PER = NS + 2                            # a rower's pieces: its stations, then its left and right side fins
HP = 8                                  # a seahorse's pieces: head, trunk (2), tail (3, the last its grip), and where its two side fins push
ROCK, CORAL, FAN, COLUMN, SHRIMP = 0, 1, 2, 3, 9      # what a solid is
LAG, RHO = W.LAG, W.RHO


# ---------------------------------------------------------------------------------------------------------------- compiled: the water

CUSHION, MEET = .025, .012                       # metres from a wall, and from another body, at which it is felt

@njit(cache=True, fastmath=True, error_model="numpy")
def _clip(v, lo, hi):
    return lo if v < lo else hi if v > hi else v


@njit(cache=True, fastmath=True, error_model="numpy")
def _free(x, y, z, t, k, origin, drift, ek, ea, ew, ep, sk, sa, sw, sp, gust, par):
    """Tank k's water at a place of the world, with nothing in its way: the slow drift, the slow eddies, and the pump's gusts."""
    x, y, z = x - origin[k, 0], y - origin[k, 1], z - origin[k, 2]
    ux, uy, uz = drift[k, 0], drift[k, 1], drift[k, 2]
    for i in range(ek.shape[1]):
        s = math.sin(x * ek[k, i, 0] + y * ek[k, i, 1] + z * ek[k, i, 2] + ew[k, i] * t + ep[k, i])
        ux += s * ea[k, i, 0]
        uy += s * ea[k, i, 1]
        uz += s * ea[k, i, 2]
    on, held, off = par[k, 1], par[k, 2], par[k, 3]
    for g in range(gust.shape[1]):
        began = gust[k, g, 0]
        if t - began > 8.0 or t < began - 1.0:
            continue
        age = t - began - (x - par[k, 6]) * gust[k, g, 1] / par[k, 4]                # the front crosses the tank
        e = _clip(age / on, 0.0, 1.0) if age < on + held else _clip(1 - (age - on - held) / off, 0.0, 1.0)
        if e <= 0:
            continue
        hx = hy = hz = 0.0
        for i in range(sk.shape[1]):                                                 # small quick eddies in the jet
            s = math.sin(x * sk[k, i, 0] + y * sk[k, i, 1] + z * sk[k, i, 2] + sw[k, i] * t + sp[k, i])
            hx += s * sa[k, i, 0]
            hy += s * sa[k, i, 1]
            hz += s * sa[k, i, 2]
        m = par[k, 0] * e
        if par[k, 9] > 0:                                                            # a jet: full along its middle, less the further off
            m *= par[k, 10] + (1 - par[k, 10]) * math.exp(-((y - par[k, 7]) ** 2 + (z - par[k, 8]) ** 2) / par[k, 9] ** 2)
        ux += m * (gust[k, g, 1] + par[k, 5] * hx)
        uy += m * (gust[k, g, 2] + par[k, 5] * hy)
        uz += m * (gust[k, g, 3] + par[k, 5] * hz)
    return ux, uy, uz


@njit(cache=True, fastmath=True, error_model="numpy")
def _slowed(x, y, z, k, nem_tank, nem_c, nem_lee, grid, grid_lo, cell, shelter):
    """How much of the free water's speed is left at a place near an anemone: slow close to the rock and the disc, and slow behind fingers."""
    f = 1.0
    for a in range(nem_c.shape[0]):
        if nem_tank[a] != k:
            continue
        dx, dy, dz = x - nem_c[a, 0], y - nem_c[a, 1], z - nem_c[a, 2]
        if dx * dx + dy * dy + dz * dz > .12:                                        # 35 cm off: nothing of it is felt
            continue
        up = dx * nem_lee[a, 3] + dy * nem_lee[a, 4] + dz * nem_lee[a, 5]            # how far out from the disc, along the way it faces
        near = _clip((nem_lee[a, 1] - math.sqrt(max(dx * dx + dy * dy + dz * dz - up * up, 0.0))) / (.238 * nem_lee[a, 1]), 0.0, 1.0)
        if near > 0:
            slow = _clip(nem_lee[a, 2] + (1 - nem_lee[a, 2]) * up / nem_lee[a, 0], nem_lee[a, 2], 1.0)
            f *= 1 - near * (1 - slow)
        gx, gy, gz = (x - grid_lo[a, 0]) / cell[a] - .5, (y - grid_lo[a, 1]) / cell[a] - .5, (z - grid_lo[a, 2]) / cell[a] - .5
        nx, ny, nz = grid.shape[1], grid.shape[2], grid.shape[3]
        if gx < 0 or gy < 0 or gz < 0 or gx >= nx - 1 or gy >= ny - 1 or gz >= nz - 1:
            continue
        i, j, l = int(gx), int(gy), int(gz)
        u, v, w = gx - i, gy - j, gz - l
        c = 0.0
        for a0 in range(2):
            for b0 in range(2):
                for c0 in range(2):
                    c += grid[a, i + a0, j + b0, l + c0] * (u if a0 else 1 - u) * (v if b0 else 1 - v) * (w if c0 else 1 - w)
        f *= math.exp(-shelter[a] * c)
    return f


@njit(cache=True, fastmath=True, error_model="numpy")
def _shelter(x, of, nem_c, grid, raw, grid_lo, cell, side, mix):
    """Count the finger pieces into each anemone's cells, each by how squarely it stands across the flow (one that lies along it shelters
    nothing: so a crown that bends lets the water through and combs flat), and from that how many stand upstream of each cell, in line. Evened out over
    time (`mix`), so that a piece crossing from cell to cell changes nothing at a stroke."""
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


@njit(cache=True, fastmath=True, error_model="numpy")
def _water(P_, t, tank_of, out, origin, drift, ek, ea, ew, ep, sk, sa, sw, sp, gust, par, nem_tank, nem_c, nem_lee, grid, grid_lo, cell, shelter):
    """The water at each of some places (each in its own tank)."""
    for e in range(P_.shape[0]):
        k = tank_of[e]
        ux, uy, uz = _free(P_[e, 0], P_[e, 1], P_[e, 2], t, k, origin, drift, ek, ea, ew, ep, sk, sa, sw, sp, gust, par)
        f = _slowed(P_[e, 0], P_[e, 1], P_[e, 2], k, nem_tank, nem_c, nem_lee, grid, grid_lo, cell, shelter)
        out[e, 0], out[e, 1], out[e, 2] = ux * f, uy * f, uz * f


# ---------------------------------------------------------------------------------------------------------------- compiled: solids

@njit(cache=True, fastmath=True, error_model="numpy")
def _deepest(px, py, pz, k, margin, sol_c, sol_r, sol_tank):
    """Where a point lies inside a solid of tank k (an ellipsoid grown by `margin`): how deep (metres, about) and which way is out."""
    deep, wx, wy, wz = 0.0, 0.0, 0.0, 0.0
    for m in range(sol_c.shape[0]):
        if sol_tank[m] != k:
            continue
        sx, sy, sz = sol_r[m, 0] + margin, sol_r[m, 1] + margin, sol_r[m, 2] + margin
        rx, ry, rz = (px - sol_c[m, 0]) / sx, (py - sol_c[m, 1]) / sy, (pz - sol_c[m, 2]) / sz
        q = math.sqrt(rx * rx + ry * ry + rz * rz)
        if q < 1:
            d = (1 - q) * min(sx, sy, sz)
            if d > deep:
                gx, gy, gz = rx / sx, ry / sy, rz / sz
                g = max(math.sqrt(gx * gx + gy * gy + gz * gz), 1e-12)
                deep, wx, wy, wz = d, gx / g, gy / g, gz / g
    return deep, wx, wy, wz


# ---------------------------------------------------------------------------------------------------------------- compiled: the rowers

@njit(cache=True, fastmath=True, error_model="numpy")
def _steer(dt, t, X, R, xi, L, kin, target, hurry, avoid, nose_to, pose, look, turning, speed, tipf, thru, felt,
           hz, amp, bend, arch, lean, flare, row, tilt, holding, far_out, lie, rollf, trim,
           tank_of_body, sol_c, sol_r, sol_tank, box_lo, box_hi,
           origin, drift, ek, ea, ew, ep, sk, sa, sw, sp, gust, par, nem_tank, nem_c, nem_lee, grid, grid_lo, cell, shelter):
    """The reflexes of every rowing fish (the motion stage's Clown.sense and Clown.steer): make the shape that takes its nose toward its
    target. Never a move: only bend, arch, beat and fins. lie[i]: how it means to lie where it stops (nose up, right side up; radians). trim[i]:
    how hard its soft back and belly fins press to tip it nose up, and its side fins against each other to roll it, -1 to 1 (`_trims`). kin[i]: most, hurry_most (lengths a second), hz0, hz1, amp0, amp1, lean_most, nose_most,
    bend_most (radians a length), turn_effort (how much of the beat a radian of turning asks for)."""
    late = min(dt / LAG, 1.0)
    for i in range(L.shape[0]):
        k = tank_of_body[i]
        Li = L[i]
        fx, fy, fz = -R[i, 0, 2], -R[i, 1, 2], -R[i, 2, 2]
        q = min(dt / .10, 1.0)
        lx, ly, lz = look[i, 0] + (fx - look[i, 0]) * q, look[i, 1] + (fy - look[i, 1]) * q, look[i, 2] + (fz - look[i, 2]) * q
        n = max(math.sqrt(lx * lx + ly * ly + lz * lz), 1e-12)
        lx, ly, lz = lx / n, ly / n, lz / n
        look[i, 0], look[i, 1], look[i, 2] = lx, ly, lz
        wy = R[i, 0, 1] * xi[i, 3] + R[i, 1, 1] * xi[i, 4] + R[i, 2, 1] * xi[i, 5]          # turning about its own up
        turning[i] += (-wy - turning[i]) * min(dt / .12, 1.0)
        tip = R[i, 0, 0] * xi[i, 3] + R[i, 1, 0] * xi[i, 4] + R[i, 2, 0] * xi[i, 5]         # how fast its nose is coming up
        tipf[i] += (tip - tipf[i]) * late
        speed[i] = xi[i, 0] * lx + xi[i, 1] * ly + xi[i, 2] * lz
        # the water it feels
        ux, uy, uz = _free(X[i, 0], X[i, 1], X[i, 2], t, k, origin, drift, ek, ea, ew, ep, sk, sa, sw, sp, gust, par)
        f = _slowed(X[i, 0], X[i, 1], X[i, 2], k, nem_tank, nem_c, nem_lee, grid, grid_lo, cell, shelter)
        ux, uy, uz = ux * f, uy * f, uz * f
        felt[i, 0], felt[i, 1], felt[i, 2] = ux, uy, uz
        thru[i] += (speed[i] - (ux * lx + uy * ly + uz * lz) - thru[i]) * late                # its speed through the water, as it feels it
        through = thru[i]
        # rock close in front of its nose: it makes for a place further out and higher, and so goes over or round
        tx, ty, tz = target[i, 0], target[i, 1], target[i, 2]
        nx_, ny_, nz_ = X[i, 0] + lx * .25 * Li, X[i, 1] + ly * .25 * Li, X[i, 2] + lz * .25 * Li
        if avoid[i] > 0:
            deep, ax, ay, az = _deepest(nx_, ny_, nz_, k, avoid[i], sol_c, sol_r, sol_tank)
            if deep > 0:
                tx, ty, tz = tx + ax * .08, ty + .06, tz + az * .08
        hl = max(math.sqrt(lx * lx + lz * lz), 1e-9)
        flx, flz = lx / hl, lz / hl                                                          # the way it faces, on the level
        rx, rz = -flz, flx
        dx, dy, dz = tx - nx_, ty - ny_, tz - nz_
        far = math.sqrt(dx * dx + dy * dy + dz * dz)
        far_out[i] = far
        ahead, across, rise = dx * flx + dz * flz, dx * rx + dz * rz, dy
        level = math.sqrt(ahead * ahead + across * across)
        yaw = math.atan2(across, ahead)
        nose = math.asin(_clip(ly, -1.0, 1.0))
        hur = hurry[i]
        most = (kin[i, 1] if hur > 1 else kin[i, 0]) * Li
        unit = kin[i, 0] * Li / .22                                                          # the motion model's speeds were a 7.5 cm clownfish's
        pivot = False
        holding[i] = level < (.45 if holding[i] else .2) * Li
        if holding[i]:                                                                       # there, or right under or over it: it holds
            want, yaw = 0.0, 0.0
        elif level < 1.2 * Li and abs(yaw) > .95:                                            # close by but not in front of it
            if abs(yaw) > 2.2 and level < .5 * Li:                                           # just behind: it backs up without turning
                want, yaw = max(3.0 * ahead, -.06 * unit), 0.0
            else:                                                                            # beside it: it turns on the spot, hardly beating
                want, pivot = 0.0, True
        else:                                                                                # in front or further off: it swims at it, bending round
            want = min(2.4 * level, most) * (.25 + .75 * max(math.cos(yaw), 0.0)) * hur
        if want > 0:                                                                         # the glass coming up ahead: it brakes for it, as it turns
            clear = 9.0
            for a in range(3):
                g = lx if a == 0 else (ly if a == 1 else lz)
                if g > .05:
                    clear = min(clear, (box_hi[k, a] - X[i, a]) / g)
                elif g < -.05:
                    clear = min(clear, (box_lo[k, a] - X[i, a]) / g)
            want = min(want, max(3.0 * (clear - .42 * Li), .15 * most))
        short = max((want - through) / most, 0.0) * (1 - .5 * abs(bend[i]) / 1.5)                                            # held back, by fingers or a current: it works harder
        b = _clip(1.5 * yaw - .10 * turning[i], -kin[i, 8], kin[i, 8])
        bend[i] += _clip(b - bend[i], -14 * dt, 14 * dt)
        arch[i] += _clip(-arch[i], -6 * dt, 6 * dt)
        pitch = _clip(math.atan2(rise, max(level, .5 * Li)), -kin[i, 7], kin[i, 7]) if (want > 0 or nose_to[i]) else lie[i, 0]
        roll = math.asin(_clip(R[i, 1, 0], -1.0, 1.0))                                       # how far its right side is raised
        rollf[i] += ((R[i, 0, 2] * xi[i, 3] + R[i, 1, 2] * xi[i, 4] + R[i, 2, 2] * xi[i, 5]) - rollf[i]) * late
        q = _clip(1.5 * (pitch - nose) - .35 * tipf[i], -1.0, 1.0)
        trim[i, 0] += _clip(q - trim[i, 0], -8 * dt, 8 * dt)
        q = _clip(.8 * ((lie[i, 1] if want == 0.0 else 0.0) - roll) - .25 * rollf[i], -1.0, 1.0)
        trim[i, 1] += _clip(q - trim[i, 1], -8 * dt, 8 * dt)
        le = _clip(.6 * (pitch - nose) - .03 * tipf[i], -kin[i, 6], kin[i, 6]) if abs(bend[i]) < .5 else 0.0
        lean[i] += _clip(le - lean[i], -20 * dt, 20 * dt)
        brake = _clip((through - want - .04 * unit) / (.06 * unit), 0.0, 1.0) if (through > .05 * unit and want >= 0 and not pivot) else 0.0
        brake = max(brake, pose[i])
        flare[i] += _clip(brake - flare[i], -10 * dt, 10 * dt)
        h = _clip(rise / (.4 * Li), -1.0, 1.0)                                               # height it gets on its side fins, its body staying near level
        rising = abs(h) > .5
        if rising:
            r0 = r1 = .9 * abs(h)
            ti = (1.4 if h > 0 else -1.4) - nose                                             # up and down in the world, however it lies
        else:
            e = _clip((want - through) / (.05 * unit), -1.0, 1.0)
            turn = _clip(1.3 * yaw, -1.2, 1.2)
            r0, r1, ti = _clip(e + turn, -1.0, 1.0), _clip(e - turn, -1.0, 1.0), 0.0
        row[i, 0] += _clip(r0 - row[i, 0], -16 * dt, 16 * dt)
        row[i, 1] += _clip(r1 - row[i, 1], -16 * dt, 16 * dt)
        tilt[i, 0] += _clip(ti - tilt[i, 0], -10 * dt, 10 * dt)
        tilt[i, 1] += _clip(ti - tilt[i, 1], -10 * dt, 10 * dt)
        effort = _clip(abs(want) / most + kin[i, 9] * abs(yaw) * ((0.0 if rising else .45) if pivot else 1.0) + 1.5 * short, 0.0, 1.35)
        amp[i] += _clip(kin[i, 4] + kin[i, 5] * effort - amp[i], -4 * dt, 4 * dt)            # never still: it waddles in place too
        hz[i] += _clip(kin[i, 2] + kin[i, 3] * effort * max(hur, 1.0) - hz[i], -12 * dt, 12 * dt)


@njit(cache=True, fastmath=True, error_model="numpy")
def _trims(R, trim, power, pb, push):
    """What tips and rolls a rower on the spot, as a fish's own fins do it: the soft back and belly fins, waving, press the rear body down (or up)
    while the side fins press the other way in front of them: a couple; and one side fin presses up while the other presses down. Newtons on those
    pieces, along the body's own up. power[i]: the most each can press, from its fins' areas and the speed they wave at."""
    front, rear = 5, 11                                                  # stations at 0.31 and 0.69 of the length
    for i in range(trim.shape[0]):
        a, b = trim[i, 0] * power[i, 0], trim[i, 1] * power[i, 1]
        e = i * PER
        for q in range(3):
            up = R[i, q, 1]
            push[e + rear, q] -= a * up
            push[e + front, q] += a * up
            push[e + NS, q] -= b * up                                    # the left side fin down, the right one up: its right side rises
            push[e + NS + 1, q] += b * up


@njit(cache=True, fastmath=True, error_model="numpy")
def _fins(dt, L, hz, beat, row, tilt, flare, fin_at, fin_len, fin_wide, pr, pt, pn, pb, fin):
    """Each rower's two side fins where the rowing has them: broadside on the back sweep, feathered on the way forward (motion: Clown.shape)."""
    c52, half_pi = math.radians(52.0), math.pi / 2
    for i in range(L.shape[0]):
        beat[i] += hz[i] * dt
        j = i * PER + fin_at[i]
        hold = flare[i]
        for side in range(2):
            sign = -1.0 if side == 0 else 1.0
            a = tilt[i, side] * (1 - hold)
            ct, st = math.cos(a), math.sin(a)
            th = 2 * math.pi * (beat[i] + .5 * side)                 # left and right take turns
            e = row[i, side]
            phi = c52 + math.radians(18 + 20 * abs(e)) * math.sin(th)
            forward = .5 + .5 * math.tanh(3 * math.cos(th))          # 1 while the fin swings forward
            psi = half_pi * ((1 - max(-e, 0.0)) * forward + (1 - max(e, 0.0)) * (1 - forward))     # 0 broadside, a quarter turn feathered
            phi, psi = phi * (1 - hold) + half_pi * hold, psi * (1 - hold)
            cp, sp_, cs, ss = math.cos(phi), math.sin(phi), math.cos(psi), math.sin(psi)
            k = i * PER + NS + side
            for q in range(3):
                along, up, x = pt[j, q], pb[j, q], sign * pn[j, q]
                z, y = ct * along - st * up, ct * up + st * along    # the stroke's plane, tipped: the back sweep also presses down
                d, w = cp * z + sp_ * x, -sp_ * z + cp * x
                root = pr[j, q] + x * (fin_wide[i] / 2 * L[i]) - up * .035 * L[i]
                pr[k, q] = root + d * (.62 * fin_len[i] * L[i])
                pn[k, q] = cs * w + ss * y
                pt[k, q] = -ss * w + cs * y
                pb[k, q] = d
                fin[i, side, 0, q], fin[i, side, 1, q], fin[i, side, 2, q] = root, d, pt[k, q]


# ---------------------------------------------------------------------------------------------------------------- compiled: the anemones

@njit(cache=True, fastmath=True, error_model="numpy")
def _nem(dt, t, new_water, x, root, rest, L0, open_, of, K, prof, up, kink, A_, B_, kd, kl, ev, cw, cp, ca, carry, touch, hit,
         near, sol_c, sol_r, glass_z, stick,
         fc, fa, fu, ft, fhalf, fv, fclown, fX, freach, fpush, stung, wat,
         nem_k, origin, drift, ek, ea, ew, ep, sk, sa, sw, sp, gust, par, nem_tank, nem_c, nem_lee, grid, grid_lo, cell, shelter):
    """One step of every finger of every anemone (the motion stage's Anemone.step, strand by strand). `fc` .. `fv`: the fishes' stations as
    flat ellipsoids (centres, across, up, along, half sizes, velocities); `fpush` gets what the fingers cost each of them."""
    S, n = x.shape[0], x.shape[1]
    dh, ov, fr = np.zeros((n - 1, 3)), np.zeros((n - 1, 3)), np.zeros((3, 3))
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
        if new_water:                                                   # the water, once a tick: the free water at three places of the finger and
            for q in range(3):                                          # between them by halves, then how much each piece's own place leaves of it
                j = 1 + 3 * q
                fr[q, 0], fr[q, 1], fr[q, 2] = _free(x[s, j + 1, 0], x[s, j + 1, 1], x[s, j + 1, 2], t, k, origin, drift, ek, ea, ew, ep, sk, sa, sw, sp, gust, par)
            for j in range(n - 1):
                q = _clip((j - 1) / 3.0, 0.0, 1.999)
                i0 = int(q)
                f = _slowed(x[s, j + 1, 0], x[s, j + 1, 1], x[s, j + 1, 2], k, nem_tank, nem_c, nem_lee, grid, grid_lo, cell, shelter)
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
                sx, sy, sz = sol_r[mi, 0] + .003, sol_r[mi, 1] + .003, sol_r[mi, 2] + .003
                rx, ry, rz = (px - sol_c[mi, 0]) / sx, (py - sol_c[mi, 1]) / sy, (pz - sol_c[mi, 2]) / sz
                q = math.sqrt(rx * rx + ry * ry + rz * rz)
                if q < 1:
                    d = (1 - q) * min(sx, sy, sz)
                    if d > deep:
                        gx, gy, gz = rx / sx, ry / sy, rz / sz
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
                    if not fclown[c]:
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


# ---------------------------------------------------------------------------------------------------------------- compiled: bodies and walls

@njit(cache=True, fastmath=True, error_model="numpy")
def _stations(owner, X, R, xi, pr, pt, pn, pb, solid, was, dt, first, fc, fa, fu, ft, fv):
    """Every solid piece of every swimming body in the world: its middle, its axes (across, up, along) and how fast it moves."""
    c = 0
    for e in range(owner.shape[0]):
        if not solid[e]:
            continue
        o = owner[e]
        for i in range(3):
            fc[c, i] = X[o, i] + R[o, i, 0] * pr[e, 0] + R[o, i, 1] * pr[e, 1] + R[o, i, 2] * pr[e, 2]
            fa[c, i] = R[o, i, 0] * pn[e, 0] + R[o, i, 1] * pn[e, 1] + R[o, i, 2] * pn[e, 2]
            fu[c, i] = R[o, i, 0] * pb[e, 0] + R[o, i, 1] * pb[e, 1] + R[o, i, 2] * pb[e, 2]
            ft[c, i] = R[o, i, 0] * pt[e, 0] + R[o, i, 1] * pt[e, 1] + R[o, i, 2] * pt[e, 2]
            fv[c, i] = 0.0 if first else (fc[c, i] - was[c, i]) / dt
            was[c, i] = fc[c, i]
        c += 1


@njit(cache=True, fastmath=True, error_model="numpy")
def _add(n, cw, cn, a, ea, b, eb, wx, wy, wz, gap, touch, xi, ax, ay, az, bx, by, bz, ox, oy, oz):
    """One more touching place, if it matters: which body and piece, against which (or -1: the set), the way out, the slowest it may be leaving, and
    how far from its piece's middle it is (o: at a deep body's back or belly). ax.. and bx..: the places from the two bodies' own origins."""
    least = -min(math.sqrt(2 * touch[0] * gap), 40 * gap) if gap > 0 else min(-8 * gap, touch[1])      # as steady braking has it
    v = (xi[a, 0] + xi[a, 4] * az - xi[a, 5] * ay) * wx + (xi[a, 1] + xi[a, 5] * ax - xi[a, 3] * az) * wy + (xi[a, 2] + xi[a, 3] * ay - xi[a, 4] * ax) * wz
    if b >= 0:
        v -= (xi[b, 0] + xi[b, 4] * bz - xi[b, 5] * by) * wx + (xi[b, 1] + xi[b, 5] * bx - xi[b, 3] * bz) * wy + (xi[b, 2] + xi[b, 3] * by - xi[b, 4] * bx) * wz
    if n >= cw.shape[0] or v > least + .08:                              # leaving fast enough, or not coming fast enough to matter
        return n
    cn[n, 4], cn[n, 5], cn[n, 6] = ox, oy, oz
    cw[n, 0], cw[n, 1], cw[n, 2], cw[n, 3] = a, ea, b, eb
    cn[n, 0], cn[n, 1], cn[n, 2] = wx, wy, wz
    cn[n, 3] = least
    return n + 1


@njit(cache=True, fastmath=True, error_model="numpy")
def _walls(n, cw, cn, owner, tank_of, solid, fc, fu, fhalf, touch, skin, sol_c, sol_r, sol_tank, box_lo, box_hi, bed, origin, X, xi):
    """Which solid pieces are near rock, coral, glass, sand or the surface. A deep body is tried at its middle, its back and its belly."""
    c = -1
    for e in range(owner.shape[0]):
        if not solid[e]:
            continue
        c += 1
        o, k = owner[e], tank_of[e]
        rad = fhalf[c, 0] + skin
        reach = max(fhalf[c, 1] - fhalf[c, 0], 0.0)
        for part in range(3 if reach > 1e-4 else 1):
            off = 0.0 if part == 0 else (reach if part == 1 else -reach)
            px, py, pz = fc[c, 0] + fu[c, 0] * off, fc[c, 1] + fu[c, 1] * off, fc[c, 2] + fu[c, 2] * off
            ox, oy, oz = fu[c, 0] * off, fu[c, 1] * off, fu[c, 2] * off
            ax, ay, az = px - X[o, 0], py - X[o, 1], pz - X[o, 2]
            deep, wx, wy, wz = _deepest(px, py, pz, k, rad + CUSHION, sol_c, sol_r, sol_tank)
            if deep > 0:
                n = _add(n, cw, cn, o, e, -1, -1, wx, wy, wz, CUSHION - deep, touch, xi, ax, ay, az, 0.0, 0.0, 0.0, ox, oy, oz)
            gap = box_hi[k, 2] - (pz + rad)                              # the front glass,
            if gap < CUSHION:
                n = _add(n, cw, cn, o, e, -1, -1, 0.0, 0.0, -1.0, gap, touch, xi, ax, ay, az, 0.0, 0.0, 0.0, ox, oy, oz)
            gap = pz - rad - box_lo[k, 2]                                # the back,
            if gap < CUSHION:
                n = _add(n, cw, cn, o, e, -1, -1, 0.0, 0.0, 1.0, gap, touch, xi, ax, ay, az, 0.0, 0.0, 0.0, ox, oy, oz)
            gap = box_hi[k, 0] - (px + rad)                              # the ends,
            if gap < CUSHION:
                n = _add(n, cw, cn, o, e, -1, -1, -1.0, 0.0, 0.0, gap, touch, xi, ax, ay, az, 0.0, 0.0, 0.0, ox, oy, oz)
            gap = px - rad - box_lo[k, 0]
            if gap < CUSHION:
                n = _add(n, cw, cn, o, e, -1, -1, 1.0, 0.0, 0.0, gap, touch, xi, ax, ay, az, 0.0, 0.0, 0.0, ox, oy, oz)
            gap = box_hi[k, 1] - (py + rad)                              # the surface
            if gap < CUSHION:
                n = _add(n, cw, cn, o, e, -1, -1, 0.0, -1.0, 0.0, gap, touch, xi, ax, ay, az, 0.0, 0.0, 0.0, ox, oy, oz)
            gap = py - rad - (origin[k, 1] + bed[k, 0] + bed[k, 1] * _clip(-(pz - origin[k, 2]) / bed[k, 2], 0.0, 1.0))      # and the sand
            if gap < CUSHION:
                n = _add(n, cw, cn, o, e, -1, -1, 0.0, 1.0, 0.0, gap, touch, xi, ax, ay, az, 0.0, 0.0, 0.0, ox, oy, oz)
    return n


@njit(cache=True, fastmath=True, error_model="numpy")
def _bump(n, cw, cn, tank_of_body, X, first_piece, n_piece, solid_ix, reach, fc, fa, fu, ft, fhalf, touch, skin, nearest, xi):
    """Which animals' bodies are near each other: each station of one (its middle, back and belly) against the nearest station of the other.
    `nearest[a]`: how near another body's middle came to a's, for the minds."""
    nb = X.shape[0]
    for a in range(nb):
        nearest[a] = 9.0
    for a in range(nb):
        for b in range(nb):
            if a == b or tank_of_body[a] != tank_of_body[b]:
                continue
            dx, dy, dz = X[a, 0] - X[b, 0], X[a, 1] - X[b, 1], X[a, 2] - X[b, 2]
            far = math.sqrt(dx * dx + dy * dy + dz * dz)
            if far < nearest[a]:
                nearest[a] = far
            if far > reach[a] + reach[b] + MEET:
                continue
            for ea in range(first_piece[a], first_piece[a] + n_piece[a], 2):
                ca = solid_ix[ea]
                if ca < 0:
                    continue
                rad = fhalf[ca, 0]
                span = max(fhalf[ca, 1] - rad, 0.0)
                for part in range(3 if span > 1e-4 else 1):
                    off = 0.0 if part == 0 else (span if part == 1 else -span)
                    px, py, pz = fc[ca, 0] + fu[ca, 0] * off, fc[ca, 1] + fu[ca, 1] * off, fc[ca, 2] + fu[ca, 2] * off
                    best, at, wx, wy, wz = 1.0, -1, 0.0, 0.0, 0.0
                    for eb in range(first_piece[b], first_piece[b] + n_piece[b]):
                        cb = solid_ix[eb]
                        if cb < 0:
                            continue
                        rx, ry, rz = px - fc[cb, 0], py - fc[cb, 1], pz - fc[cb, 2]
                        s0, s1, s2 = fhalf[cb, 0] + rad + skin + MEET, fhalf[cb, 1] + rad + skin + MEET, fhalf[cb, 2] + rad + skin + MEET
                        e0 = (rx * fa[cb, 0] + ry * fa[cb, 1] + rz * fa[cb, 2]) / s0
                        e1 = (rx * fu[cb, 0] + ry * fu[cb, 1] + rz * fu[cb, 2]) / s1
                        e2 = (rx * ft[cb, 0] + ry * ft[cb, 1] + rz * ft[cb, 2]) / s2
                        q = math.sqrt(e0 * e0 + e1 * e1 + e2 * e2)
                        if q >= best:
                            continue
                        best, at = q, eb
                        wx = e0 / s0 * fa[cb, 0] + e1 / s1 * fu[cb, 0] + e2 / s2 * ft[cb, 0]
                        wy = e0 / s0 * fa[cb, 1] + e1 / s1 * fu[cb, 1] + e2 / s2 * ft[cb, 1]
                        wz = e0 / s0 * fa[cb, 2] + e1 / s1 * fu[cb, 2] + e2 / s2 * ft[cb, 2]
                    if at >= 0:
                        cb = solid_ix[at]
                        g = max(math.sqrt(wx * wx + wy * wy + wz * wz), 1e-12)
                        deep = (1 - best) * (min(fhalf[cb, 0], fhalf[cb, 1], fhalf[cb, 2]) + rad + skin + MEET)
                        n = _add(n, cw, cn, a, ea, b, at, wx / g, wy / g, wz / g, MEET - deep, touch, xi,
                                 px - X[a, 0], py - X[a, 1], pz - X[a, 2], fc[cb, 0] - X[b, 0], fc[cb, 1] - X[b, 1], fc[cb, 2] - X[b, 2],
                                 fu[ca, 0] * off, fu[ca, 1] * off, fu[ca, 2] * off)
    return n


@njit(cache=True, fastmath=True, error_model="numpy")
def _inverse(M, out):
    """A body's 6 x 6 mass (symmetric, positive) turned about, by elimination: M is used up."""
    for i in range(6):
        for j in range(6):
            out[i, j] = 1.0 if i == j else 0.0
    for p in range(6):
        d = 1.0 / M[p, p]
        for j in range(6):
            M[p, j] *= d
            out[p, j] *= d
        for i in range(6):
            if i != p:
                g = M[i, p]
                for j in range(6):
                    M[i, j] -= g * M[p, j]
                    out[i, j] -= g * out[p, j]


@njit(cache=True, fastmath=True, error_model="numpy")
def _touching(dt, n, cw, cn, F, R, xi, first_piece, n_piece, pr, pt, pn, pb, mu, mn, mb, iroll, push):
    """The pushes that keep every touching place to what it may do: closing on a wall no faster than its gap allows, and easing out again if
    it is in. Found together, body by body, from each body's own mass with the water it carries (as swim.py sums it), so a touch slows a fish and
    holds it and can neither throw it nor let it through. (Springs could not be had right: stiff enough to hold a fish going broadside, they threw
    a snout.) Newtons on the pieces; what a touch at a deep body's back or belly does to its roll goes on through its two side fins, as a couple.
    Bodies below `F` are rowers: they have those."""
    nb = R.shape[0]
    held = np.zeros(nb, np.int64)
    for c in range(n):
        held[cw[c, 0]] = 1
        if cw[c, 2] >= 0:
            held[cw[c, 2]] = 1
    Mi, vel = np.zeros((nb, 6, 6)), np.zeros((nb, 6))
    J, D = np.zeros((3, 6)), np.zeros((3, 3))
    J[0, 0] = J[1, 1] = J[2, 2] = 1.0
    r, t, m, b = np.zeros(3), np.zeros(3), np.zeros(3), np.zeros(3)
    for o in range(nb):
        if not held[o]:
            continue
        M = np.zeros((6, 6))
        for e in range(first_piece[o], first_piece[o] + n_piece[o]):
            for i in range(3):
                r[i] = R[o, i, 0] * pr[e, 0] + R[o, i, 1] * pr[e, 1] + R[o, i, 2] * pr[e, 2]
                t[i] = R[o, i, 0] * pt[e, 0] + R[o, i, 1] * pt[e, 1] + R[o, i, 2] * pt[e, 2]
                m[i] = R[o, i, 0] * pn[e, 0] + R[o, i, 1] * pn[e, 1] + R[o, i, 2] * pn[e, 2]
                b[i] = R[o, i, 0] * pb[e, 0] + R[o, i, 1] * pb[e, 1] + R[o, i, 2] * pb[e, 2]
            J[0, 4], J[0, 5], J[1, 3], J[1, 5], J[2, 3], J[2, 4] = r[2], -r[1], -r[2], r[0], r[1], -r[0]
            for i in range(3):
                for j in range(3):
                    D[i, j] = mn[e] * m[i] * m[j] + mb[e] * b[i] * b[j]
                    M[3 + i, 3 + j] += iroll[e] * t[i] * t[j]
                D[i, i] += mu[e]
            for i in range(6):
                for j in range(6):
                    q = 0.0
                    for k in range(3):
                        if J[k, i] != 0.0:
                            q += J[k, i] * (D[k, 0] * J[0, j] + D[k, 1] * J[1, j] + D[k, 2] * J[2, j])
                    M[i, j] += q
        _inverse(M, Mi[o])
        for i in range(6):
            vel[o, i] = xi[o, i]
    G, Y, soft, lam, arm, roll = np.zeros((n, 2, 6)), np.zeros((n, 2, 6)), np.zeros(n), np.zeros(n), np.zeros(n), np.zeros(nb)
    for c in range(n):
        for s in range(2):
            o, e = cw[c, 2 * s], cw[c, 2 * s + 1]
            if o < 0:
                continue
            sign = 1.0 if s == 0 else -1.0
            for i in range(3):
                r[i] = R[o, i, 0] * pr[e, 0] + R[o, i, 1] * pr[e, 1] + R[o, i, 2] * pr[e, 2]
                G[c, s, i] = sign * cn[c, i]
            G[c, s, 3] = r[1] * G[c, s, 2] - r[2] * G[c, s, 1]
            G[c, s, 4] = r[2] * G[c, s, 0] - r[0] * G[c, s, 2]
            G[c, s, 5] = r[0] * G[c, s, 1] - r[1] * G[c, s, 0]
            if s == 0 and o < F:
                turn = ((cn[c, 5] * cn[c, 2] - cn[c, 6] * cn[c, 1]) * R[o, 0, 2] + (cn[c, 6] * cn[c, 0] - cn[c, 4] * cn[c, 2]) * R[o, 1, 2]
                        + (cn[c, 4] * cn[c, 1] - cn[c, 5] * cn[c, 0]) * R[o, 2, 2])
                arm[c] = turn                                            # the part about its own length: the roll
                for i in range(3):
                    G[c, s, 3 + i] += turn * R[o, i, 2]
            for i in range(6):
                q = 0.0
                for j in range(6):
                    q += Mi[o, i, j] * G[c, s, j]
                Y[c, s, i] = q
                soft[c] += q * G[c, s, i]
    for sweep in range(8):
        for c in range(n):
            v = 0.0
            for s in range(2):
                o = cw[c, 2 * s]
                if o >= 0:
                    for i in range(6):
                        v += G[c, s, i] * vel[o, i]
            more = max(lam[c] + (cn[c, 3] - v) / max(soft[c], 1e-12), 0.0) - lam[c]
            if more == 0.0:
                continue
            lam[c] += more
            for s in range(2):
                o = cw[c, 2 * s]
                if o >= 0:
                    for i in range(6):
                        vel[o, i] += Y[c, s, i] * more
    for c in range(n):
        if lam[c] > 0:
            roll[cw[c, 0]] += arm[c] * lam[c] / dt
            for s in range(2):
                e = cw[c, 2 * s + 1]
                if e >= 0:
                    for i in range(3):
                        push[e, i] += G[c, s, i] * lam[c] / dt
    for o in range(F):
        if roll[o] != 0.0:                                               # a couple about the tail's axis, on the left fin's piece and the right one's
            e = first_piece[o] + NS
            sx, sy = pr[e + 1, 0] - pr[e, 0], pr[e + 1, 1] - pr[e, 1]    # from left to right, across the body (its own axes: right, up)
            q = roll[o] / max(sx * sx + sy * sy, 1e-8)
            for i in range(3):
                f = q * (-sy * R[o, i, 0] + sx * R[o, i, 1])
                push[e + 1, i] += f
                push[e, i] -= f


# ---------------------------------------------------------------------------------------------------------------- compiled: the seahorses

@njit(cache=True, fastmath=True, error_model="numpy")
def _horses(dt, F, X, R, xi, pr, first_piece, hk, grip, perch, target, wish, yawf, effort, phase, push, felt_h,
            tank_of_body, origin, drift, ek, ea, ew, ep, sk, sa, sw, sp, gust, par, t):
    """Each seahorse's reflexes and what its fins and its hold put on its body. hk[h]: thrust number (half rho C area), the fin's wave speed,
    the side fins' most push, the hold's spring and damper, how far the side fins sit apart, how near a perch it takes hold, fin beats a second."""
    late = min(dt / LAG, 1.0)
    for h in range(grip.shape[0]):
        b = F + h
        e0 = first_piece[b]
        fx, fy, fz = -R[b, 0, 2], -R[b, 1, 2], -R[b, 2, 2]
        yaw = math.atan2(fx, -fz)
        yawf[h] += (-xi[b, 4] - yawf[h]) * late                          # its turning to the right, felt a little late
        tipx = X[b, 0] + R[b, 0, 0] * pr[e0 + 5, 0] + R[b, 0, 1] * pr[e0 + 5, 1] + R[b, 0, 2] * pr[e0 + 5, 2]
        tipy = X[b, 1] + R[b, 1, 0] * pr[e0 + 5, 0] + R[b, 1, 1] * pr[e0 + 5, 1] + R[b, 1, 2] * pr[e0 + 5, 2]
        tipz = X[b, 2] + R[b, 2, 0] * pr[e0 + 5, 0] + R[b, 2, 1] * pr[e0 + 5, 1] + R[b, 2, 2] * pr[e0 + 5, 2]
        k = tank_of_body[b]
        ux, uy, uz = _free(X[b, 0], X[b, 1], X[b, 2], t, k, origin, drift, ek, ea, ew, ep, sk, sa, sw, sp, gust, par)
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


@njit(cache=True, fastmath=True, error_model="numpy")
def _physics(dt, t, new_water, tick, trim, power, owner, tank_of, tank_of_body, X, R, xi, pr, pt, pn, pb, solid, solid_ix, first_piece, n_piece, reach, was, first,
             fc, fa, fu, ft, fhalf, fv, closing, mu, mn, mb, iroll, kroll, kroll0, skin, push, nearest,
             L, hz, beat, row, tilt, flare, fin_at, fin_len, fin_wide, fin,
             sol_c, sol_r, sol_tank, box_lo, box_hi, bed, origin,
             x, root, rest, L0, open_, of, K, prof, up, kink, A_, B_, kd, kl, ev, cw, cp, ca, carry, touch, hit, near, glass_z, stick,
             nfish0, fclown, fpush, stung, wat, nem_k, side, raw, mix,
             grip, perch, target_h, wish, yawf, effort, phase_h, hk, felt_h,
             drift, ek, ea, ew, ep, sk, sa, sw, sp, gust, par, nem_tank, nem_c, nem_lee, grid, grid_lo, cell, shelter):
    """Everything between the spines' new shapes and the swim step: the fins, the fingers, the walls, the bodies, the seahorses' fins and holds.
    Leaves in `push` the newtons on every piece."""
    F = L.shape[0]
    _fins(dt, L, hz, beat, row, tilt, flare, fin_at, fin_len, fin_wide, pr, pt, pn, pb, fin)
    _stations(owner, X, R, xi, pr, pt, pn, pb, solid, was, dt, first, fc, fa, fu, ft, fv)
    for e in range(push.shape[0]):
        push[e, 0] = push[e, 1] = push[e, 2] = 0.0
        # what resists a roll grows with its square, as any drag; swim.py takes it in proportion, right at 1 radian a second. A tang, a tall flat
        # disc carrying far more water broadside than edge on, tumbled at a touch without this.
        o = owner[e]
        kroll[e] = kroll0[e] * max(1.0, abs(R[o, 0, 2] * xi[o, 3] + R[o, 1, 2] * xi[o, 4] + R[o, 2, 2] * xi[o, 5])) if o < F else kroll0[e]
    if x.shape[0]:
        for a in range(nem_c.shape[0]):                                   # which side the water comes from, at each crown
            ux, uy, uz = _free(nem_c[a, 0], nem_c[a, 1] + .06, nem_c[a, 2], t, nem_k[a], origin, drift, ek, ea, ew, ep, sk, sa, sw, sp, gust, par)
            if abs(ux) > .004:
                side[a] = 1.0 if ux > 0 else -1.0
        if new_water:                                                     # the fingers step once a tick; what they cost the fish holds for the tick
            again = first or int(t * 60 + 1e-6) % 2 == 0                  # the water at the fingers changes over tenths of a second: every other tick
            if again:
                _shelter(x, of, nem_c, grid, raw, grid_lo, cell, side, min(2 * mix, 1.0))
            for c in range(nfish0):
                fpush[c, 0] = fpush[c, 1] = fpush[c, 2] = 0.0
            _nem(tick, t, again, x, root, rest, L0, open_, of, K, prof, up, kink, A_, B_, kd, kl, ev, cw, cp, ca, carry, touch, hit, near, sol_c, sol_r, glass_z, stick,
                 fc[:nfish0], fa[:nfish0], fu[:nfish0], ft[:nfish0], fhalf[:nfish0], fv[:nfish0], fclown, X, reach, fpush, stung, wat,
                 nem_k, origin, drift, ek, ea, ew, ep, sk, sa, sw, sp, gust, par, nem_tank, nem_c, nem_lee, grid, grid_lo, cell, shelter)
        c = 0
        for e in range(owner.shape[0]):
            if solid[e]:
                if c < nfish0:
                    push[e, 0] += fpush[c, 0]
                    push[e, 1] += fpush[c, 1]
                    push[e, 2] += fpush[c, 2]
                c += 1
    _trims(R, trim, power, pb, push)
    pairs, ways = np.zeros((500, 4), np.int64), np.zeros((500, 7))
    c = _walls(0, pairs, ways, owner, tank_of, solid, fc, fu, fhalf, closing, skin, sol_c, sol_r, sol_tank, box_lo, box_hi, bed, origin, X, xi)
    c = _bump(c, pairs, ways, tank_of_body, X, first_piece, n_piece, solid_ix, reach, fc, fa, fu, ft, fhalf, closing, skin, nearest, xi)
    if c:
        _touching(dt, c, pairs, ways, F, R, xi, first_piece, n_piece, pr, pt, pn, pb, mu, mn, mb, iroll, push)
    if grip.shape[0]:
        _horses(dt, F, X, R, xi, pr, first_piece, hk, grip, perch, target_h, wish, yawf, effort, phase_h, push, felt_h,
                tank_of_body, origin, drift, ek, ea, ew, ep, sk, sa, sw, sp, gust, par, t)


# ---------------------------------------------------------------------------------------------------------------- compiled: the walkers

@njit(cache=True, fastmath=True, error_model="numpy")
def _walk(dt, t, pos, on, head, vel, goal, walking, wk, gait, normal, hold,
          tank, sol_c, sol_r, sol_tank, sol_kind, box_lo, box_hi, bed, origin,
          drift, ek, ea, ew, ep, sk, sa, sw, sp, gust, par):
    """Each shrimp on the rock or the sand: its legs push it toward its goal, the water's drag resists, its feet hold against the water up to a
    grip. `on`: the solid it stands on, or -1 for the sand. wk[i]: walking speed, the time its legs take to bring it to speed, body lengths a
    stride, its grip (newtons), its length."""
    for i in range(pos.shape[0]):
        k = tank[i]
        px, py, pz = pos[i, 0], pos[i, 1], pos[i, 2]
        slope = bed[k, 1] / bed[k, 2]
        if on[i] < 0:
            nx, ny, nz = 0.0, 1.0, slope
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
        ux, uy, uz = _free(px, py, pz, t, k, origin, drift, ek, ea, ew, ep, sk, sa, sw, sp, gust, par)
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
        px = _clip(px, box_lo[k, 0] + .02, box_hi[k, 0] - .02)
        pz = _clip(pz, box_lo[k, 2] + .02, box_hi[k, 2] - .02)
        floor = origin[k, 1] + bed[k, 0] + bed[k, 1] * _clip(-(pz - origin[k, 2]) / bed[k, 2], 0.0, 1.0)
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
            if sol_tank[m] != k or sol_kind[m] != ROCK or m == on[i]:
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
