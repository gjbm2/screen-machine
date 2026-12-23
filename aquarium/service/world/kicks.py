"""One kick after another: how a reef fish that is alone with its wishes gets about.

Once a kick, a quarter of a second to one and a half, a fish looks, picks a heading and a speed, turns at the start and
then coasts (Calovi 2018, Harpaz 2017). It aims off for the water, so in a stream it faces it. Model, sources and what was
measured: research_notes/Aquarium animal motion/model.md section 4.
"""
from __future__ import annotations

import math

import numpy as np

from aquarium.service.world.body import turn_one
from aquarium.service.world.compiled import clip, fast, gap, part, rock, smooth, wrap

STRIDE = 0.7                        # body lengths a tail beat carries a fish
SHARP = math.radians(45), math.radians(120)
STEEP = math.radians(20)
# lengths covered in a kick whose top speed is X lengths a kick: one beat, then a glide by the 1/v law
_X = np.linspace(STRIDE, 40, 400)
_COVERS = 0.35 * (1 + 1 / (1 + 0.5 * (_X - STRIDE))) + 2 * np.log(1 + 0.5 * (_X - STRIDE))


def bearing(p):
    return np.arctan2(p[..., 0], -p[..., 2])


def start(a, rng, k, flow, stream, reef) -> None:
    """The next kick of animals k of ``a`` (animals.Rows). ``flow``: the water that will carry each, m/s; ``stream``: the
    steady part of it; ``reef``: Terrain.arrays."""
    n = len(k)
    g, chance = rng.normal(size=(n, 5)), rng.random((n, 3))
    faces = np.ones(n)                                      # who looks up the stream: only those with a place draw for it
    m = np.flatnonzero(~a.go[k])
    faces[m] = rng.random(len(m))
    _start(a, k, flow, stream, reef, g, chance, faces, 0.7 * rng.normal(size=(n, 2)), rng.uniform(-np.pi, np.pi, (n, 3)))


@fast
def _start(a, ks, flow, stream, reef, g, chance, faces, near, anywhere):
    for n in range(len(ks)):
        i = ks[n]
        L, yaw, go = a.L[i], a.yaw[i], a.go[i]
        wx, wy, wz = flow[i, 0], flow[i, 1], flow[i, 2]
        T = clip(a.kick_time[i] * math.exp(0.35 * g[n, 0] - 0.06), 0.25, 1.5)
        x, y, z = a.aim[i, 0] - a.base[i, 0], a.aim[i, 1] - a.base[i, 1], a.aim[i, 2] - a.base[i, 2]
        level, far = math.hypot(x, z), math.sqrt(x * x + y * y + z * z) + 1e-6
        strike = False
        if go:                                              # to somewhere
            f = a.pace[i] / far
            qx, qy, qz = x * f - wx, y * f - wy, z * f - wz
            turn = wrap(math.atan2(qx, -qz) - yaw) + 0.1 * g[n, 1]
            speed = min(math.sqrt(qx * qx + qy * qy + qz * qz), 0.35 * L + 2.4 * far)
            steep = 1.1 if a.dive[i] else a.pitch_most[i]
            pitch = clip(math.atan2(y, level + 1e-6), -steep, steep)
        else:                                               # about a place
            T, turn, speed, pitch, strike = _about(a, i, x, y, z, level, wx, wy, wz, stream, T, g[n], chance[n], faces[n])

        turn += clip(a.social_turn[i] * T, -0.6, 0.6)
        speed = min(max(speed * a.social_pace[i], 0.6 * L), (9 if go else 6) * L)
        pitch += a.social_pitch[i]
        T = max(T, min(1.2 * L / speed, 1.5))               # a kick is one whole beat: the slow kick more seldom

        # look before you leap: six headings, the first that is clear at half and at full reach
        reach = speed * T + L
        room = 0.35 * L
        if go:
            reach, room = min(reach, far + 0.2 * L), room * clip(far / (2 * L), 0.4, 1.0)
        px, py, pz = a.pos[i, 0], a.pos[i, 1], a.pos[i, 2]
        rx, ry, clear = reach * math.cos(pitch), reach * math.sin(pitch), False
        for c in range(6):
            to = turn if c == 0 else turn + near[n, c - 1] if c < 3 else turn + anywhere[n, c - 3]
            hx, hz = math.sin(yaw + to) * rx, -math.cos(yaw + to) * rx
            if (pz + hz < a.z_most[i] and py + ry < a.y_most[i] and gap(px + 0.5 * hx, py + 0.5 * ry, pz + 0.5 * hz, reef) > room
                    and gap(px + hx, py + ry, pz + hz, reef) > room):
                turn, clear = to, True
                break
        if not clear:                                       # nowhere to go: off the rock, slowly
            _, ox, _, oz = rock(px, py, pz, reef)
            turn, speed = math.atan2(ox, -oz) - yaw, 0.8 * L
        turn = wrap(turn)

        top = clip(_top(speed * T / L) / T, 0.5, 1.3 * a.dash[i]) * L
        a.v0[i], a.peak[i], a.want[i], a.pitch_to[i] = a.v[i], top, speed, pitch
        a.beat[i], a.T[i], a.age[i] = min(STRIDE * L / top, 0.8 * T), T, 0.0
        a.tail[i] = top > a.fold[i] * L or strike or (abs(turn) > SHARP[0] and speed > 1.2 * a.v[i] and L < 0.1)
        turn_one(a, i, turn, 0.0)


@part
def _about(a, i, x, y, z, level, wx, wy, wz, stream, T, g, chance, faces):
    """(length, turn, speed, pitch, whether it is a strike) of a kick about a place x, y, z away."""
    yaw, cruise = a.yaw[i], a.cruise[i]
    U = math.sqrt(stream[i, 0] ** 2 + stream[i, 1] ** 2 + stream[i, 2] ** 2)
    f = a.roam[i] * (1 - 0.30 * a.alarm[i])
    hx, hz = x / f, z / f                                   # home, in roaming radii
    out = math.sqrt(hx * hx + hz * hz) + 1e-9
    f = min(1.0, 1.5 / out)
    if faces < smooth(0.012, 0.03, U) and a.pick[i] > 0:
        # in a stream: against it, wandering as measured (Ella & Genin 2024): those that feed on what drifts by; the others
        # only aim off for the water
        cm = clip(100 * U, 3.0, 21.0)
        sway = 0.8 * U * math.tan(math.radians(math.sqrt(max(a.scatter[i, 0] - a.scatter[i, 1] * math.log(cm), 100.0))))
        c = 0.5 * cruise * f
        qx, qz = hx * c - wx + sway * g[1], hz * c - wz + sway * g[2]
        turn, up = wrap(math.atan2(qx, -qz) - yaw), math.atan2(-stream[i, 0], stream[i, 2])
    else:
        # slack water: runs that turn, homeward the more the further off (form: Satoi 2016)
        dx, dz = 0.8 * math.sin(yaw) + 1.2 * hx * f, -0.8 * math.cos(yaw) + 1.2 * hz * f
        c = cruise / (math.sqrt(dx * dx + dz * dz) + 1e-9)
        qx, qz = dx * c - wx, dz * c - wz
        off = wrap(math.atan2(qx, -qz) - yaw)
        turn, up = clip(0.5 * off, -0.6, 0.6) + 0.35 * g[1], yaw
        if chance[0] < 1 - math.exp(-a.sharp[i] * T):       # Satterfield 2023
            side = (1 if off > 0 else -1) if abs(off) > 0.3 else 1 if g[3] > 0 else -1
            turn = side * (SHARP[0] + (SHARP[1] - SHARP[0]) * chance[1])
    speed = math.sqrt(qx * qx + wy * wy + qz * qz)
    if a.pick[i] > 0 and chance[2] < 1 - math.exp(-a.pick[i] * T) and out < 1.6:
        # a strike, across the stream, mostly to the side of home (Ella & Genin 2023)
        side = 1 if math.sin(math.atan2(hx, -hz) - up) * (out > 0.3) + 0.5 * g[3] > 0 else -1
        return (max(0.3, 0.54 * math.exp(0.2 * g[0])), wrap(up + side * math.radians(65 + 12 * chance[1]) - yaw),
                a.strike[i, 0] + a.strike[i, 1] * U, clip(0.38 * g[2], -0.7, 0.7), True)
    return T, turn, speed, clip(math.atan2(1.5 * y, max(0.25, level + 0.25)) + 0.087 * g[2], -STEEP, STEEP), False


@part
def _top(x):
    """The top speed of a kick that covers x lengths, lengths a kick."""
    if x <= _COVERS[0]:
        return _X[0]
    if x >= _COVERS[-1]:
        return _X[-1]
    j = np.searchsorted(_COVERS, x, side="right") - 1
    return _X[j] + (x - _COVERS[j]) * (_X[j + 1] - _X[j]) / (_COVERS[j + 1] - _COVERS[j])
