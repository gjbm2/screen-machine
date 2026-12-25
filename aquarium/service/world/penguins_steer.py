"""How a pool bird finds its way: compiled. It looks some way ahead along a fan of headings, sees what is there (floor, banks, rocks, the domes, the
walls) and who will be there by then, and takes the heading nearest the one it wants that is open. Far off that is a gentle bend, close up it turns
round. What comes out is only wants (`Feel.turn`, `.speed`, `.climb`, `.afloat`): the body does what it can about them.

And the state of a bird in the water: afloat, under it, coming up for air, in the air off a ledge, on its belly in the shallows.
"""
from __future__ import annotations

import math
from typing import NamedTuple

import numpy as np

from aquarium.service.world import solids as SO

FLOAT, UNDER, UP, LEAP, WADE, ASHORE = range(6)
WORDS = ("afloat", "under", "coming up", "leaping", "wading", "ashore")
fast = SO.fast_for(__file__, "solids.py")
FAN = np.array([0.0, .22, -.22, .5, -.5, .85, -.85, 1.3, -1.3, 1.9, -1.9, 2.6, -2.6, 3.14])      # headings it weighs, beside the one it is on and the one it wants


class Will(NamedTuple):
    """Each bird's mind as the steering reads it (all birds; the habits write the first eight)."""
    mode: np.ndarray            # FLOAT ...
    aim: np.ndarray             # the heading it wants: radians, 0 away from the wall, positive to the right
    pace: np.ndarray            # m/s
    deep: np.ndarray            # metres under the surface that it wants to be, under water
    dive: np.ndarray            # bool: it means to be under water
    land: np.ndarray            # bool: it makes for the shore and does not mind the shallows
    round: np.ndarray           # bool: it means to turn right round now
    glide: np.ndarray           # bool: it stops beating and slides
    breath: np.ndarray          # 1 fresh .. 0 it must come up
    hold: np.ndarray            # seconds of it, this dive
    gulp: np.ndarray            # seconds afloat until it is fresh again
    way: np.ndarray             # the heading it has taken
    open: np.ndarray            # 0..1: how much of its look ahead is clear that way
    hard: np.ndarray            # bool: turning round
    dodge: np.ndarray           # radians of climb to pass over or under another
    turn: np.ndarray            # what it asked last: eased
    run: np.ndarray             # metres along over which it means to glide up to breathe, this dive
    left: np.ndarray            # coming up: metres of that still to go


def will(n) -> Will:
    z, no = lambda v=0.0: np.full(n, float(v)), lambda: np.zeros(n, bool)      # noqa: E731
    return Will(np.zeros(n, np.int64), z(), z(.3), z(.6), no(), no(), no(), no(), z(1), z(25), z(1.5), z(), z(1), no(), z(), z(), z(3.5), z())


@fast
def rising(top, y, left):
    """Coming up, the slope of the path it wants: for a point just under the surface `left` metres ahead, so that it glides up at a few degrees
    and levels out under the top, as the film's bird does after its dive (0:44.9), not straight up at its own buoyancy."""
    return _clip(math.atan2(max(top - .08 - y, 0.0), max(left, .5)), .04, .42)


class Ways(NamedTuple):
    """The numbers of the scene's file (`swim`)."""
    top: float                  # the surface
    look_s: float
    near_m: float
    far_m: float
    apart: float
    behind: float               # radians: what lies further round than this it turns right round for
    bend: float                 # radians a second: the quickest it bends its way otherwise
    ease: float                 # and how much slower it is content to go then: it glides through a bend


@fast
def wrap(a):
    return (a + math.pi) % (2 * math.pi) - math.pi


@fast
def _clip(v, lo, hi):
    return lo if v < lo else hi if v > hi else v


@fast
def think(dt, part, of, who, X, xi, fwd, u, m, q, S):
    """Every `of`-th bird looks round and takes a heading; every bird steers for the one it has. `m`: Will; writes nothing but it. Returns nothing.
    who: the birds in the water, X and xi in that order; fwd, u: Feel's, all birds."""
    n = who.shape[0]
    for j in range(n):
        i = who[j]
        if (i + part) % of or m.mode[i] >= LEAP:
            continue
        under = m.mode[i] != FLOAT
        yaw = math.atan2(fwd[i, 0], -fwd[i, 2])
        sp = max(u[i], .6 * m.pace[i], .25)
        reach = _clip(q.look_s * sp, q.near_m, q.far_m) if under else _clip(q.look_s * sp, .7, 1.1)
        y, rad, slope = X[j, 1], .20, 0.0
        if under:                                                                   # along the slope it is on
            slope = _clip((q.top - m.deep[i] - y) / 1.6, -.45, .45) if m.mode[i] == UNDER else rising(q.top, y, m.left[i])
            y = min(y, q.top - .21)
        elif m.land[i]:
            y, rad = q.top + .12, .16
        else:
            y = q.top - .30
        best, bh, bo, bother, bdy = 1e9, m.way[i], 1.0, 0.0, 0.0
        for c in range(FAN.shape[0] + 1):
            h = m.way[i] + FAN[c] if c < FAN.shape[0] else m.aim[i]
            off = abs(wrap(h - m.aim[i]))
            cost = off + .30 * abs(wrap(h - yaw)) + .35 * abs(wrap(h - m.way[i]))
            if cost >= best:
                continue
            cs = math.cos(slope)
            dx, dy, dz = math.sin(h) * cs, math.sin(slope), -math.cos(h) * cs
            free = SO.ahead(X[j, 0], y, X[j, 2], dx, dy, dz, reach, rad, 0, S) / reach
            cost += 3.2 * (1 - free) + (2.0 if free < .30 else 0.0)
            if cost >= best:
                continue
            worst, wdy = 0.0, 0.0
            for k in range(n):
                if k == j:
                    continue
                px, py, pz = X[k, 0] - X[j, 0], X[k, 1] - X[j, 1], X[k, 2] - X[j, 2]
                if px * px + pz * pz > 16.0 or abs(py) > 1.4:
                    continue
                wx, wy, wz = xi[k, 0] - sp * dx, xi[k, 1] - sp * dy, xi[k, 2] - sp * dz
                ww = wx * wx + wy * wy + wz * wz
                t = _clip(-(px * wx + py * wy + pz * wz) / max(ww, 1e-6), 0.0, q.look_s)
                ex, ey, ez = px + wx * t, (py + wy * t) * 1.4, pz + wz * t
                d = math.sqrt(ex * ex + ey * ey + ez * ez)
                if d < q.apart:
                    v = (1 - d / q.apart) * (1 - .55 * t / q.look_s)
                    if v > worst:
                        worst, wdy = v, py + wy * t
            cost += 3.6 * worst
            if cost < best:
                best, bh, bo, bother, bdy = cost, h, free, worst, wdy
        m.way[i], m.open[i] = wrap(bh), bo
        want = 0.0
        if under and bother > .12:                                                  # still too close that way: over it, or under it
            want = .42 if bdy < 0 or (bdy == 0 and i % 2) else -.42
        m.dodge[i] += (want - m.dodge[i]) * .5


@fast
def steer(dt, who, X, f, m, q, S):
    """What each wants of its body now. `f`: penguins_body.Feel."""
    for j in range(who.shape[0]):
        i = who[j]
        mode = m.mode[i]
        yaw = math.atan2(f.fwd[i, 0], -f.fwd[i, 2])
        err = wrap(m.way[i] - yaw)
        under = mode == UNDER or mode == UP
        if under and (abs(err) > q.behind or m.open[i] < .40 and abs(err) > .9 or m.round[i] and abs(err) > .9):
            m.hard[i] = True
        elif not under or abs(err) < .45:
            m.hard[i] = False
            if abs(err) < .45:
                m.round[i] = False
        most = (4.5 if m.hard[i] else q.bend) if under else .8
        ask = _clip((2.6 if under else 1.6) * err, -most, most) if mode < LEAP else 0.0
        if mode == FLOAT and m.pace[i] < .05 and abs(err) < .5:                     # it lies there and does not mind which way it points
            ask = 0.0
        m.turn[i] += (ask - m.turn[i]) * min(dt / (.05 if m.hard[i] else .15), 1.0)
        f.turn[i] = m.turn[i]
        f.afloat[i] = mode == FLOAT or mode == WADE
        if mode == FLOAT or mode == WADE:
            f.speed[i], f.climb[i] = m.pace[i], 0.0
        elif mode == LEAP:
            f.speed[i], f.climb[i] = 0.0, -.6
        elif mode == UP:
            m.left[i] = max(m.left[i] - f.u[i] * dt, 0.0)
            f.speed[i], f.climb[i] = m.pace[i], rising(q.top, X[j, 1], m.left[i])
        else:
            x, z, on = X[j, 0], X[j, 2], .5 * max(f.u[i], .4)
            bed = max(SO.floor(x, z, 0, S), SO.floor(x + on * f.fwd[i, 0], z + on * f.fwd[i, 2], 0, S), SO.floor(x + 2 * on * f.fwd[i, 0], z + 2 * on * f.fwd[i, 2], 0, S))
            level = min(max(q.top - m.deep[i], bed + .36), q.top - .24)
            f.climb[i] = _clip(1.9 * (level - X[j, 1]) + m.dodge[i], -.80, .45)
            f.speed[i] = 0.0 if m.glide[i] else m.pace[i] * (.62 if m.hard[i] and abs(err) > 1.0 else 1.0 if m.hard[i] else 1.0 - q.ease * min(abs(m.turn[i]) / q.bend, 1.0)) * (.7 + .3 * m.open[i])


@fast
def modes(dt, who, X, xi, clear, m, q, S, now):
    """Under and up again. now[i]: 1 it has just gone under, 2 come up, 3 fallen in, 4 it floats off the beach, 5 it is on it, 6 out of the water."""
    for j in range(who.shape[0]):
        i = who[j]
        y, mode = X[j, 1], m.mode[i]
        now[i] = 0
        water = q.top - SO.floor(X[j, 0], X[j, 2], 0, S)
        if mode == FLOAT:
            m.breath[i] = min(m.breath[i] + dt / m.gulp[i], 1.0)
            if m.dive[i] and m.breath[i] >= 1 and water > .85 and not m.land[i]:
                m.mode[i], now[i] = UNDER, 1
            elif m.land[i] and water < .42 and clear[j, SO.BED] < .1:
                m.mode[i], now[i] = WADE, 5
        elif mode == UNDER:
            m.breath[i] -= dt / m.hold[i]
            if m.breath[i] <= 0 or not m.dive[i]:
                m.mode[i], m.left[i] = UP, m.run[i]
        elif mode == UP:
            m.breath[i] = max(m.breath[i] - dt / m.hold[i], 0.0)
            if y > q.top - .14:
                m.mode[i], now[i] = FLOAT, 2
        elif mode == LEAP:
            if y < q.top - .10:
                m.mode[i], now[i] = UNDER, 3
        elif mode == WADE:
            if m.land[i]:
                if water < .11:
                    now[i] = 6
            elif water > .36:
                m.mode[i], now[i] = FLOAT, 4
