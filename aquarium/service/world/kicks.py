"""One kick after another: how a reef fish that is alone with its wishes gets about.

Once a kick, a quarter of a second to one and a half, a fish looks, picks a heading and a speed, turns at the start and
then coasts (Calovi 2018, Harpaz 2017). It aims off for the water, so in a stream it faces it. Model, sources and what was
measured: research_notes/Aquarium animal motion/model.md section 4.
"""
from __future__ import annotations

import numpy as np

from aquarium.service.protocol import heading

STRIDE = 0.7                        # body lengths a tail beat carries a fish
SHARP = np.radians((45, 120))
STEEP = np.radians(20)
# lengths covered in a kick whose top speed is X lengths a kick: one beat, then a glide by the 1/v law
_X = np.linspace(STRIDE, 40, 400)
_COVERS = 0.35 * (1 + 1 / (1 + 0.5 * (_X - STRIDE))) + 2 * np.log(1 + 0.5 * (_X - STRIDE))


def wrap(a):
    return (a + np.pi) % (2 * np.pi) - np.pi


def smooth(a, b, x):
    q = np.minimum(np.maximum((x - a) / (b - a), 0), 1)
    return q * q * (3 - 2 * q)


def bearing(p):
    return np.arctan2(p[..., 0], -p[..., 2])


def start(a, k, flow, stream, terrain) -> None:
    """The next kick of animals k. ``flow``: the water that will carry each, m/s; ``stream``: the steady part of it."""
    r, n, L = a.rng, len(k), a.L[k]
    g, chance = r.normal(size=(n, 5)), r.random((n, 3))
    w, yaw, x = flow[k], a.yaw[k], a.base[k]
    U = np.sqrt((stream[k] ** 2).sum(1))
    long = a.kick_time[k]
    T = np.minimum(np.maximum(long * np.exp(0.35 * g[:, 0] - 0.06), 0.25), 1.5)
    want = a.aim[k] - x
    level = np.hypot(want[:, 0], want[:, 2])
    go = a.go[k]

    # to somewhere
    far = np.sqrt((want ** 2).sum(1)) + 1e-6
    q = want * (a.pace[k] / far)[:, None] - w
    turn = wrap(bearing(q) - yaw) + 0.1 * g[:, 1]
    speed = np.minimum(np.sqrt((q ** 2).sum(1)), 0.35 * L + 2.4 * far)
    steep = np.where(a.dive[k], 1.1, a.pitch_most[k])
    pitch = np.minimum(np.maximum(np.arctan2(want[:, 1], level + 1e-6), -steep), steep)
    strike = np.zeros(n, bool)

    # about a place
    m = np.flatnonzero(~go)
    if len(m):
        i, wm, gm, ym, Um, Tm, lm = k[m], w[m], g[m], yaw[m], U[m], T[m], level[m]
        cruise = a.cruise[i]
        home = want[m] * [1, 0, 1] / (a.roam[i] * (1 - 0.30 * a.alarm[i]))[:, None]     # in roaming radii
        out = np.sqrt((home ** 2).sum(1)) + 1e-9
        # slack water: runs that turn, homeward the more the further off (form: Satoi 2016)
        d = 0.8 * heading(ym, 0 * ym) + 1.2 * home * np.minimum(1, 1.5 / out)[:, None]
        q = d * (cruise / (np.sqrt((d ** 2).sum(1)) + 1e-9))[:, None] - wm
        off = wrap(bearing(q) - ym)
        t = np.minimum(np.maximum(0.5 * off, -0.6), 0.6) + 0.35 * gm[:, 1]
        sharp = chance[m, 0] < 1 - np.exp(-a.sharp[i] * Tm)                             # Satterfield 2023
        side = np.where(np.abs(off) > 0.3, np.sign(off), np.where(gm[:, 3] > 0, 1, -1))
        t = np.where(sharp, side * (SHARP[0] + (SHARP[1] - SHARP[0]) * chance[m, 1]), t)
        v = np.sqrt((q ** 2).sum(1))
        p = np.arctan2(1.5 * want[m, 1], np.maximum(0.25, lm + 0.25)) + 0.087 * gm[:, 2]
        p = np.minimum(np.maximum(p, -STEEP), STEEP)
        # in a stream: against it, wandering as measured (Ella & Genin 2024)
        feeds = a.pick[i] > 0
        cm = np.minimum(np.maximum(100 * Um, 3), 21)
        sway = 0.8 * Um * np.tan(np.radians(np.sqrt(np.maximum(a.scatter[i, 0] - a.scatter[i, 1] * np.log(cm), 100))))
        q = home * (0.5 * cruise * np.minimum(1, 1.5 / out))[:, None] - wm
        q[:, 0] += sway * gm[:, 1]
        q[:, 2] += sway * gm[:, 2]
        # those that feed on what drifts by; the others only aim off for the water
        faces = feeds & (r.random(len(m)) < smooth(0.012, 0.03, Um))
        t, v = np.where(faces, wrap(bearing(q) - ym), t), np.where(faces, np.sqrt((q ** 2).sum(1)), v)
        # a strike, across the stream, mostly to the side of home (Ella & Genin 2023)
        hit = feeds & (chance[m, 2] < 1 - np.exp(-a.pick[i] * Tm)) & (out < 1.6)
        up = np.where(faces, bearing(-stream[i]), ym)
        side = np.where(np.sin(bearing(home) - up) * (out > 0.3) + 0.5 * gm[:, 3] > 0, 1, -1)
        t = np.where(hit, wrap(up + side * np.radians(65 + 12 * chance[m, 1]) - ym), t)
        v = np.where(hit, a.strike[i, 0] + a.strike[i, 1] * Um, v)
        p = np.where(hit, np.minimum(np.maximum(0.38 * gm[:, 2], -0.7), 0.7), p)
        T[m] = np.where(hit, np.maximum(0.3, 0.54 * np.exp(0.2 * gm[:, 0])), Tm)
        turn[m], speed[m], pitch[m], strike[m] = t, v, p, hit

    turn = turn + np.minimum(np.maximum(a.social_turn[k] * T, -0.6), 0.6)
    speed = np.minimum(np.maximum(speed * a.social_pace[k], 0.6 * L), np.where(go, 9, 6) * L)
    pitch = pitch + a.social_pitch[k]
    T = np.maximum(T, np.minimum(1.2 * L / speed, 1.5))             # a kick is one whole beat: the slow kick more seldom

    # look before you leap: six headings, the first that is clear at half and at full reach
    reach = speed * T + L
    reach = np.where(go, np.minimum(reach, far + 0.2 * L), reach)[:, None]
    room = 0.35 * L * np.where(go, np.minimum(np.maximum(far / (2 * L), 0.4), 1), 1)
    tries = turn[:, None] + np.c_[np.zeros(n), 0.7 * r.normal(size=(n, 2)), r.uniform(-np.pi, np.pi, (n, 3))]
    ways = heading(yaw[:, None] + tries, np.broadcast_to(pitch[:, None], tries.shape)) * reach[..., None]
    here = a.pos[k][:, None]
    d = terrain.sample(np.stack([here + 0.5 * ways, here + ways]))[0].min(0)
    end = here + ways
    ok = (d > room[:, None]) & (end[..., 2] < a.z_most[k][:, None]) & (end[..., 1] < a.y_most[k][:, None])
    rows, first = np.arange(n), ok.argmax(1)
    turn = tries[rows, first]
    shut = np.flatnonzero(~ok[rows, first])
    if len(shut):                                                   # nowhere to go: off the rock, slowly
        turn[shut] = bearing(terrain.sample(a.pos[k[shut]])[1]) - yaw[shut]
        speed[shut] = 0.8 * L[shut]
    turn = wrap(turn)

    top = np.minimum(np.maximum(np.interp(speed * T / L, _COVERS, _X) / T, 0.5), 1.3 * a.dash[k]) * L
    a.v0[k], a.peak[k], a.want[k], a.pitch_to[k] = a.v[k], top, speed, pitch
    a.beat[k], a.T[k], a.age[k] = np.minimum(STRIDE * L / top, 0.8 * T), T, 0.0
    a.tail[k] = (top > a.fold[k] * L) | strike | ((np.abs(turn) > SHARP[0]) & (speed > 1.2 * a.v[k]) & (L < 0.1))
    a.bends.turn_by(k, turn)
