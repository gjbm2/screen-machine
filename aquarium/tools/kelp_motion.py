"""Giant kelp moving in a swell, as grey shapes through both real TVs: the rough physical model of the one thing that matters in the kelp view
(aquarium/handover/kelp.md, "what kind of thing the hero is"; stage note aquarium/handover/wip/kelp/motion.md).

    aquarium/tools/builder_cpu.sh python -m aquarium.tools.kelp_motion trace                         # numbers, nothing drawn (a minute)
    aquarium/tools/builder_cpu.sh python -m aquarium.tools.kelp_motion sheet --out SHEET.jpg         # twelve frames of the left TV, a third of a second apart
    aquarium/tools/builder_cpu.sh python -m aquarium.tools.kelp_motion still --out BOTH.jpg          # both TVs at one moment
    aquarium/tools/builder_cpu.sh python -m aquarium.tools.kelp_motion compare --out COMPARE.jpg     # the film's twelve frames above ours
    aquarium/tools/builder_cpu.sh python -m aquarium.tools.kelp_motion film --out CLIP.mp4           # 20 s, 30 a second, both TVs side by side

What it is. Nothing here is an animal, so nothing here is on swim.py: this is the physics of a plant, and only the water drives it.
- The water: a swell (linear waves over 6.6 m of water: to and fro, more at the top than at the bed, a little up and down), a slow tide, and a
  few slow eddies. `flow()` gives its velocity and acceleration anywhere, at any time. Nothing else in this file has a clock.
- A frond is a rope: nodes joined by links that do not stretch, moored at the holdfast. It has no stiffness. On it sit the blades: each a small
  float on a stalk that keeps its angle to the rope, then a limp ribbon of four links. Floats lift; ribbons weigh a little.
- Every node is pushed by the water that passes it: hard across a ribbon's face, hardly at all along it or edge on; and it is carried by the
  water's own acceleration. So the rope goes where the water goes, late and less near the foot; a ribbon streams when water passes the rope and
  sinks when it does not. None of that is written anywhere: it is what the forces give.
- A ribbon bends across its width, never edgewise, so its face turns to the plane it is bent in; and it resists twist a little, from its base.
- Plants are grown from the published numbers (research_notes/Aquarium views/kelp-and-school.md: fronds on a plant, blades on a frond, where
  they sit, how big). Their places are the layout's (kelp_sketch.py). The rock is the layout's too, as meshes, so that it hides what is behind it.

Not here: blades do not touch each other or the stems; no light through a blade (grey); no fish (they come on swim.py, in the world stage).
"""
from __future__ import annotations

import argparse
import math
import subprocess
import tempfile
import time
from pathlib import Path

import numpy as np
from numba import njit

from aquarium.service import panes as room
from aquarium.tools import kelp_sketch as K
from aquarium.tools import scene_film as F
from aquarium.tools.common import renders, workspace

RHO, G = 1025.0, 9.81
SCREENS = K.SCREENS                                 # the left TV, the right TV

# -- the water
# The swell: (half travel of the water at the surface, metres; period, s; length, m; heading, degrees from the viewer's right toward the back; phase).
# 7.2 s and 53 m go together in 6.6 m of water; 5.1 s and 34 m likewise. Two trains, so no two swings are the same.
SWELL = [tuple(w) for w in K.SCENE["water"]["swell"]]      # the scene's own file (aquarium/scene/kelp.json): the animals' water is the same
TIDE = tuple(K.SCENE["water"]["tide"])              # m/s at the surface, to the right and toward the back: it gives the plants their lean
EDDIES, EDDY = int(K.SCENE["water"]["eddies"]["count"]), float(K.SCENE["water"]["eddies"]["speed"])      # slow eddies: how many, and the speed of each (m/s)

# -- the plant (SI). A link of rope, a float, a link of ribbon.
LINK = 0.30                                         # metres of rope a node
STIPE = 0.007                                       # the rope's thickness
ROPE_MASS, ROPE_WEIGHT = 0.03, -0.004               # kg a node with the water it carries; newtons upward
FLOAT_MASS, FLOAT_LIFT, FLOAT_DRAG = 0.02, 0.14, 0.5      # kg; newtons of lift at most; drag coefficient
FLOAT_PER = 2.5                                     # newtons of lift a square metre of its blade: a float is as big as its blade needs
FLOAT_TILT, FLOAT_HOLD = 0.95, 0.15                 # radians from the rope; how firmly its stalk holds that angle (share a sub-step)
BLADE_THICK, BLADE_DENSE = 0.001, 1055.0            # metres; kg/m3 (the sea is 1025): a ribbon sinks, very slowly
BLADE_CD, BLADE_CF = 1.2, 0.03                      # drag across the face; along it and edge on
BLADE_LONG = 5.0                                    # a blade's length over its width
LIMP = (0.004, 0.0008)                              # a ribbon's own hold on its shape, base and tip (share a sub-step): firm by the float, loose after
ARCH = -0.5                                         # a blade's own shape: each link bent over from the last (its tangent), away from the rope's tip
CURL, WRING = 0.3, 0.35                             # and, blade by blade and link by link, this much more or less; its twist a link (radians)
SHED, STROUHAL = 0.6, 0.2                           # the eddies a ribbon sheds as water passes it push it from side to side: how hard (of its drag), how often
FACE, TWIST = 8.0, 2.0                              # a second: how fast a face turns into the plane of its bend; how fast twist evens out along it
# The published counts and sizes are of 26 wild fronds; the film's plants (an aquarium's) are bushier, and their blades bigger. To look like the
# film: this many times the blades on a frond, each this much longer and wider. To be set from photographs when the plant is modelled.
BLADES_MORE, BLADE_BIGGER = 1.0, 1.75
# The young plants on the ledge and the frond by the glass (the shapes stage, 24 Dec): by the paper's numbers a 3.3 m frond carried 20 blades of
# 0.29 m, and through the right TV at life size that was a few leaves on wires beside the photographs (a blade every 5 to 15 cm of stipe, 0.3 to
# 0.5 m long, also on small plants). So on a young plant: this many times the blades again, each this much longer again. Tall plants are as they were.
YOUNG_MORE, YOUNG_BIGGER = 1.6, 1.35
# The tall plants close to the glass (the world stage, 24 Dec): beside the film the near column's sheets were still too few and too narrow. The film's
# overlap like roof tiles from the picture's edge inward. (1.3 times the blades as well, on two plants, was a solid wall over two thirds of the TV.)
NEAR, NEAR_MORE, NEAR_BIGGER = 2.5, 1.0, 1.25
TIE = (0.10, 0.20)                                  # metres: the fronds of one plant wind round each other; how far a frond can get from the next
SUB, ITER = 4, 3                                    # sub-steps a frame of 1/30 s; passes over the links

# -- how much of each plant is made, by distance behind the glass: (fronds of a tall plant, of a young one, blades kept 1 in n)
DETAIL = [(2.5, 40, 14, 1), (6.0, 24, 14, 2), (99.0, 16, 8, 3)]
NEAR_FLOATS = 5.0                                   # metres: floats are drawn nearer than this

GREY = {"blade": 0.028, "rope": 0.005, "float": 0.05, "rock": 0.075, "speck": 0.9}
SIGHT = float(K.SCENE["water"]["sight"])             # metres at which a dark thing has 2 % of its contrast left: the scene's own number
SPECKS = 320


# ---------------------------------------------------------------------------------------------------------------- the water

def sea(seed=int(K.SCENE["water"]["eddies"]["seed"])):
    """The swell, the eddies and the tide as arrays for `flow`."""
    wv = np.array([[a, 2 * np.pi / per, 2 * np.pi / long * np.cos(np.radians(deg)), -2 * np.pi / long * np.sin(np.radians(deg)), ph]
                   for a, per, long, deg, ph in SWELL])
    rng = np.random.default_rng(seed)
    tb = np.zeros((EDDIES, 9))
    for i in range(EDDIES):
        q = rng.normal(size=3)
        q *= 2 * np.pi / rng.uniform(0.4, 1.8) / np.linalg.norm(q)
        e = np.cross(q, rng.normal(size=3))
        e /= np.linalg.norm(e)                                                    # across its own wave: no water is made or lost
        tb[i] = [*q, *e, EDDY, q[0] * TIDE[0] + q[2] * TIDE[1] + rng.uniform(-0.25, 0.25), rng.uniform(0, 6.28)]
    return wv, tb, np.array(TIDE)


@njit(cache=True, fastmath=True)
def flow(px, py, pz, t, wv, tb, cur, deep, top):
    """The water at a point: its velocity, its acceleration, and how far the surface above it stands over its rest height."""
    H = top - deep
    hy = min(max(py - deep, 0.0), H)
    ux = uy = uz = ax = ay = az = eta = 0.0
    for i in range(wv.shape[0]):
        a, om, kx, kz, ph = wv[i, 0], wv[i, 1], wv[i, 2], wv[i, 3], wv[i, 4]
        k = math.sqrt(kx * kx + kz * kz)
        th = kx * px + kz * pz - om * t + ph
        c, s = math.cos(th), math.sin(th)
        ch, sh = math.cosh(k * hy) / math.cosh(k * H), math.sinh(k * hy) / math.cosh(k * H)
        ux += a * om * ch * c * kx / k
        uz += a * om * ch * c * kz / k
        uy += a * om * sh * s
        ax += a * om * om * ch * s * kx / k
        az += a * om * om * ch * s * kz / k
        ay -= a * om * om * sh * c
        eta += a * math.tanh(k * H) * c
    f = 0.35 + 0.65 * hy / H
    ux += cur[0] * f
    uz += cur[1] * f
    for i in range(tb.shape[0]):
        th = tb[i, 0] * px + tb[i, 1] * py + tb[i, 2] * pz - tb[i, 7] * t + tb[i, 8]
        s, c = math.sin(th) * tb[i, 6], -math.cos(th) * tb[i, 6] * tb[i, 7]
        ux += tb[i, 3] * s
        uy += tb[i, 4] * s
        uz += tb[i, 5] * s
        ax += tb[i, 3] * c
        ay += tb[i, 4] * c
        az += tb[i, 5] * c
    return ux, uy, uz, ax, ay, az, eta


# ---------------------------------------------------------------------------------------------------------------- the plants' physics

@njit(cache=True, fastmath=True)
def step(x, v, old, att, nrm, par, par2, pf, rest, im, lift, kind, kn, kt, az, limp, t, h, iters, wv, tb, cur, deep, top, ledge, tilt, hold,
         face, twist, ta, tb2, tl, curl, wring, shed, wide, strength, strouhal):
    """One sub-step of every node of every plant. kind 0: rope, 1: float, 2: ribbon. Nodes come parents first."""
    n = x.shape[0]
    ct, st = math.cos(tilt), math.sin(tilt)
    for i in range(n):
        old[i, 0], old[i, 1], old[i, 2] = x[i, 0], x[i, 1], x[i, 2]
        if im[i] == 0.0:
            continue
        ux, uy, uz, ax, ay, az_, eta = flow(x[i, 0], x[i, 1], x[i, 2], t, wv, tb, cur, deep, top)
        # carried by the water's own acceleration; lifted or weighed down
        vx, vy, vz = v[i, 0] + h * ax, v[i, 1] + h * (ay + lift[i] * im[i]), v[i, 2] + h * az_
        rx, ry, rz = ux - vx, uy - vy, uz - vz
        sp = math.sqrt(rx * rx + ry * ry + rz * rz) + 0.02
        if kind[i] == 1:                                           # a float: the same push from every side
            g = h * kn[i] * sp * im[i]
            g = g / (1 + g)
            vx, vy, vz = vx + rx * g, vy + ry * g, vz + rz * g
        else:
            if kind[i] == 0:                                       # rope: its axis is its length; the water pushes across it
                p = par[i]
                ex, ey, ez = x[i, 0] - x[p, 0], x[i, 1] - x[p, 1], x[i, 2] - x[p, 2]
                q = 1 / max(math.sqrt(ex * ex + ey * ey + ez * ez), 1e-9)
                ex, ey, ez = ex * q, ey * q, ez * q
                ka, kp = kt[i], kn[i]
            else:                                                  # ribbon: its axis is its face's normal; the water pushes along that
                ex, ey, ez = nrm[i, 0], nrm[i, 1], nrm[i, 2]
                ka, kp = kn[i], kt[i]
            ra = rx * ex + ry * ey + rz * ez
            ga, gp = h * ka * sp * im[i], h * kp * sp * im[i]
            if kind[i] == 2:
                # the water that passes a ribbon leaves it in eddies, now from one edge, now from the other: a push across its face that
                # changes side every few widths of water gone by. It is felt as a cross-flow of a share of the water's speed past it
                # (so it is in the same step as the drag, and can never outrun it)
                past = sp - 0.02
                shed[i] += 6.2832 * strouhal * past / wide[i] * h
                ra += strength * past * math.sin(shed[i])
                rx += ex * strength * past * math.sin(shed[i])
                ry += ey * strength * past * math.sin(shed[i])
                rz += ez * strength * past * math.sin(shed[i])
            ga, gp = ga / (1 + ga), gp / (1 + gp)
            vx += ex * ra * ga + (rx - ex * ra) * gp
            vy += ey * ra * ga + (ry - ey * ra) * gp
            vz += ez * ra * ga + (rz - ez * ra) * gp
        v[i, 0], v[i, 1], v[i, 2] = vx, vy, vz
        x[i, 0] += h * vx
        x[i, 1] += h * vy
        x[i, 2] += h * vz
    high = np.empty(wv.shape[0])
    for w in range(wv.shape[0]):
        high[w] = wv[w, 0] * math.tanh(math.sqrt(wv[w, 2] ** 2 + wv[w, 3] ** 2) * (top - deep))
    for it in range(iters):
        for i in range(n):
            if im[i] == 0.0:
                continue
            # what a plant cannot pass: the surface, the rock under it, the glass
            if x[i, 1] > top - 0.5:
                eta = 0.0
                for w in range(wv.shape[0]):
                    eta += high[w] * math.cos(wv[w, 2] * x[i, 0] + wv[w, 3] * x[i, 2] - wv[w, 1] * t + wv[w, 4])
                if x[i, 1] > top + eta - 0.015:
                    x[i, 1] = top + eta - 0.015
            inx, iny = x[i, 0] - (ledge[2] + ledge[3] * x[i, 2]), ledge[0] - ledge[1] * x[i, 2] + 0.015 - x[i, 1]
            if inx > 0 and iny > 0:                                # in the ledge: out by the nearer way, its top or its face
                if iny < inx + 0.015:
                    x[i, 1] += iny
                else:
                    x[i, 0] -= inx + 0.015
            if x[i, 1] < deep + 0.015:
                x[i, 1] = deep + 0.015
            if x[i, 2] > -0.04:
                x[i, 2] = -0.04
            p, p2 = par[i], par2[i]
            if p2 >= 0:                                            # a float sits somewhere along a link of rope
                f = pf[i]
                bx, by, bz = x[p, 0] * (1 - f) + x[p2, 0] * f, x[p, 1] * (1 - f) + x[p2, 1] * f, x[p, 2] * (1 - f) + x[p2, 2] * f
                wa = (1 - f) * (1 - f) * im[p] + f * f * im[p2]
                att[i, 0], att[i, 1], att[i, 2] = bx, by, bz
                if it == 0:                                        # the stalk holds its angle to the rope: out to its own side, and upward along it
                    tx, ty, tz = x[p2, 0] - x[p, 0], x[p2, 1] - x[p, 1], x[p2, 2] - x[p, 2]
                    q = 1 / max(math.sqrt(tx * tx + ty * ty + tz * tz), 1e-9)
                    tx, ty, tz = tx * q, ty * q, tz * q
                    ex, ey, ez = nrm[p, 0], nrm[p, 1], nrm[p, 2]
                    d = ex * tx + ey * ty + ez * tz
                    ex, ey, ez = ex - d * tx, ey - d * ty, ez - d * tz
                    q = 1 / max(math.sqrt(ex * ex + ey * ey + ez * ez), 1e-9)
                    ex, ey, ez = ex * q, ey * q, ez * q
                    gx, gy, gz = ty * ez - tz * ey, tz * ex - tx * ez, tx * ey - ty * ex
                    ca, sa = math.cos(az[i]), math.sin(az[i])
                    ox, oy, oz = ex * ca + gx * sa, ey * ca + gy * sa, ez * ca + gz * sa
                    # (the float is moved and the rope is moved back by as much momentum: a stalk cannot push on nothing)
                    q = hold / (im[i] + wa)
                    dx = q * (bx + rest[i] * (ct * tx + st * ox) - x[i, 0])
                    dy = q * (by + rest[i] * (ct * ty + st * oy) - x[i, 1])
                    dz = q * (bz + rest[i] * (ct * tz + st * oz) - x[i, 2])
                    x[i, 0] += im[i] * dx
                    x[i, 1] += im[i] * dy
                    x[i, 2] += im[i] * dz
                    g1, g2_ = (1 - f) * im[p], f * im[p2]
                    x[p, 0] -= g1 * dx
                    x[p, 1] -= g1 * dy
                    x[p, 2] -= g1 * dz
                    x[p2, 0] -= g2_ * dx
                    x[p2, 1] -= g2_ * dy
                    x[p2, 2] -= g2_ * dz
                    bx, by, bz = x[p, 0] * (1 - f) + x[p2, 0] * f, x[p, 1] * (1 - f) + x[p2, 1] * f, x[p, 2] * (1 - f) + x[p2, 2] * f
                    att[i, 0], att[i, 1], att[i, 2] = bx, by, bz
            else:
                bx, by, bz, wa, f = x[p, 0], x[p, 1], x[p, 2], im[p], 0.0
                if kind[i] == 2 and it == 0 and limp[i] > 0:       # a ribbon straightens itself, barely
                    if kind[p] == 1:
                        cx, cy, cz = att[p, 0], att[p, 1], att[p, 2]
                    else:
                        g2 = par[p]
                        cx, cy, cz = x[g2, 0], x[g2, 1], x[g2, 2]
                    tx, ty, tz = bx - cx, by - cy, bz - cz
                    q = 1 / max(math.sqrt(tx * tx + ty * ty + tz * tz), 1e-9)
                    # its own shape: each link bent a little from the last, across its width
                    tx, ty, tz = tx * q + curl[i] * nrm[i, 0], ty * q + curl[i] * nrm[i, 1], tz * q + curl[i] * nrm[i, 2]
                    q = rest[i] / max(math.sqrt(tx * tx + ty * ty + tz * tz), 1e-9)
                    g = limp[i] / (im[i] + im[p])
                    dx, dy, dz = g * (bx + tx * q - x[i, 0]), g * (by + ty * q - x[i, 1]), g * (bz + tz * q - x[i, 2])
                    x[i, 0] += im[i] * dx
                    x[i, 1] += im[i] * dy
                    x[i, 2] += im[i] * dz
                    x[p, 0] -= im[p] * dx
                    x[p, 1] -= im[p] * dy
                    x[p, 2] -= im[p] * dz
                    bx, by, bz = x[p, 0], x[p, 1], x[p, 2]
            dx, dy, dz = x[i, 0] - bx, x[i, 1] - by, x[i, 2] - bz
            ln = max(math.sqrt(dx * dx + dy * dy + dz * dz), 1e-9)
            c = (ln - rest[i]) / (im[i] + wa) / ln
            x[i, 0] -= im[i] * c * dx
            x[i, 1] -= im[i] * c * dy
            x[i, 2] -= im[i] * c * dz
            if p2 >= 0:
                g1, g2_ = (1 - f) * im[p] * c, f * im[p2] * c
                x[p, 0] += g1 * dx
                x[p, 1] += g1 * dy
                x[p, 2] += g1 * dz
                x[p2, 0] += g2_ * dx
                x[p2, 1] += g2_ * dy
                x[p2, 2] += g2_ * dz
            else:
                g1 = im[p] * c
                x[p, 0] += g1 * dx
                x[p, 1] += g1 * dy
                x[p, 2] += g1 * dz
        for k in range(ta.shape[0]):                               # fronds of one plant, wound round each other: a loose tie, slack until it is taut
            i, j = ta[k], tb2[k]
            dx, dy, dz = x[i, 0] - x[j, 0], x[i, 1] - x[j, 1], x[i, 2] - x[j, 2]
            ln = math.sqrt(dx * dx + dy * dy + dz * dz)
            if ln > tl[k] and im[i] + im[j] > 0:
                c = (ln - tl[k]) / (im[i] + im[j]) / ln
                x[i, 0] -= im[i] * c * dx
                x[i, 1] -= im[i] * c * dy
                x[i, 2] -= im[i] * c * dz
                x[j, 0] += im[j] * c * dx
                x[j, 1] += im[j] * c * dy
                x[j, 2] += im[j] * c * dz
    for i in range(n):
        if im[i] == 0.0:
            continue
        v[i, 0], v[i, 1], v[i, 2] = (x[i, 0] - old[i, 0]) / h, (x[i, 1] - old[i, 1]) / h, (x[i, 2] - old[i, 2]) / h
    # the faces: carried round with their links, turned into the plane of the bend, evened out from the base
    for i in range(n):
        if im[i] == 0.0 or kind[i] == 1:
            continue
        p = par[i]
        bx, by, bz = x[p, 0], x[p, 1], x[p, 2]
        tx, ty, tz = x[i, 0] - bx, x[i, 1] - by, x[i, 2] - bz
        q = 1 / max(math.sqrt(tx * tx + ty * ty + tz * tz), 1e-9)
        tx, ty, tz = tx * q, ty * q, tz * q
        nx, ny, nz = nrm[i, 0], nrm[i, 1], nrm[i, 2]
        if kind[i] == 2:
            # the link before this one: the float's stalk for the first link of a ribbon
            if kind[p] == 1:
                sx, sy, sz = x[p, 0] - att[p, 0], x[p, 1] - att[p, 1], x[p, 2] - att[p, 2]
            else:
                g2 = par[p]
                sx, sy, sz = x[p, 0] - x[g2, 0], x[p, 1] - x[g2, 1], x[p, 2] - x[g2, 2]
            q = 1 / max(math.sqrt(sx * sx + sy * sy + sz * sz), 1e-9)
            cx, cy, cz = tx - sx * q, ty - sy * q, tz - sz * q               # the bend: how this link turns from the one before
            d = cx * tx + cy * ty + cz * tz
            cx, cy, cz = cx - d * tx, cy - d * ty, cz - d * tz
            sg = 1.0 if nx * cx + ny * cy + nz * cz >= 0 else -1.0
            nx += h * face * sg * cx
            ny += h * face * sg * cy
            nz += h * face * sg * cz
            if kind[p] == 1:
                # at its base the face looks along the rope: the blade lies across the plane of rope and stalk
                g2, g3 = par[p], par2[p]
                rx, ry, rz = x[g3, 0] - x[g2, 0], x[g3, 1] - x[g2, 1], x[g3, 2] - x[g2, 2]
                d = rx * sx * q + ry * sy * q + rz * sz * q
                rx, ry, rz = rx - d * sx * q, ry - d * sy * q, rz - d * sz * q
                q2 = 1 / max(math.sqrt(rx * rx + ry * ry + rz * rz), 1e-9)
                rx, ry, rz = rx * q2, ry * q2, rz * q2
                if rx * nx + ry * ny + rz * nz < 0:                  # (its side is fixed here: the arch is over, away from the rope's tip)
                    nx, ny, nz = -nx, -ny, -nz
                k = h * twist * 3
            else:
                # the face of the link before, turned by this blade's own twist
                rx, ry, rz = nrm[p, 0], nrm[p, 1], nrm[p, 2]
                cw, sw = math.cos(wring[i]), math.sin(wring[i])
                rx, ry, rz = (rx * cw + (ty * rz - tz * ry) * sw, ry * cw + (tz * rx - tx * rz) * sw, rz * cw + (tx * ry - ty * rx) * sw)
                k = h * twist
            if rx * nx + ry * ny + rz * nz < 0:
                rx, ry, rz = -rx, -ry, -rz
            nx += k * (rx - nx)
            ny += k * (ry - ny)
            nz += k * (rz - nz)
        d = nx * tx + ny * ty + nz * tz
        nx, ny, nz = nx - d * tx, ny - d * ty, nz - d * tz
        q = math.sqrt(nx * nx + ny * ny + nz * nz)
        if q > 1e-6:
            nrm[i, 0], nrm[i, 1], nrm[i, 2] = nx / q, ny / q, nz / q


@njit(cache=True, fastmath=True)
def drift(s, t, h, wv, tb, cur, deep, top, box):
    """Specks: they go where the water goes, and sink a little. One that leaves the box comes in at the other side."""
    for i in range(s.shape[0]):
        ux, uy, uz, ax, ay, az, eta = flow(s[i, 0], s[i, 1], s[i, 2], t, wv, tb, cur, deep, top)
        s[i, 0] += h * ux
        s[i, 1] += h * (uy - 0.004)
        s[i, 2] += h * uz
        for k in range(3):
            if s[i, k] < box[k, 0]:
                s[i, k] += box[k, 1] - box[k, 0]
            elif s[i, k] > box[k, 1]:
                s[i, k] -= box[k, 1] - box[k, 0]


# ---------------------------------------------------------------------------------------------------------------- growing the plants

def frond_share(x):
    """A frond's length as a share of the plant's longest, by its rank (Jackson, James and North 1985)."""
    return 0.016 + 0.50 * x - 1.0 * x ** 2 + 4.5 * x ** 3 - 3.0 * x ** 4


def below_tip(x):
    """How far below the tip a blade sits, as a share of the frond, by its number from the tip over the count."""
    return np.clip(-0.0046 + 0.77 * x - 2.5 * x ** 2 + 4.9 * x ** 3 - 2.3 * x ** 4, 0, 1)


def area_share(x):
    return np.clip(0.039 + 2.8 * x + 0.048 * x ** 2 - 7.3 * x ** 3 + 4.7 * x ** 4, 0.05, 1)


def biggest(cm):
    """The biggest blade of a frond of this length, cm2."""
    return np.maximum(-0.45 + 0.38 * cm - 0.000098 * cm ** 2, 20.0)


class Forest:
    """Every node of every plant, and what is drawn from them."""

    def __init__(self, seed=3):
        self.rng = np.random.default_rng(seed)
        self.n = 0
        self.cols = {k: [] for k in ("x", "nrm", "par", "par2", "pf", "rest", "im", "lift", "kind", "kn", "kt", "az", "limp", "curl", "wring", "shed", "wide")}
        self.ties = []                                              # (node, node, metres)
        self.fronds, self.blades, self.plants = [], [], []          # (first node, nodes, plant); (float node, width, phase, plant, drawn float); places
        self.tide = np.array([TIDE[0], 0.0, TIDE[1]]) / np.hypot(*TIDE)

    def _node(self, x, nrm, par, par2=-1, pf=0.0, rest=0.0, mass=0.0, lift=0.0, kind=0, kn=0.0, kt=0.0, az=0.0, limp=0.0, curl=0.0, wring=0.0, shed=0.0,
              wide=1.0):
        c = self.cols
        c["x"].append(x), c["nrm"].append(nrm), c["par"].append(par), c["par2"].append(par2), c["pf"].append(pf), c["rest"].append(rest)
        c["im"].append(1 / mass if mass else 0.0), c["lift"].append(lift), c["kind"].append(kind), c["kn"].append(kn), c["kt"].append(kt)
        c["az"].append(az), c["limp"].append(limp), c["curl"].append(curl), c["wring"].append(wring), c["shed"].append(shed), c["wide"].append(wide)
        self.n += 1
        return self.n - 1

    def plant(self, x, d, foot, tall):
        rng = self.rng
        fronds, young, thin = next((a, b, c) for far, a, b, c in DETAIL if d < far)
        count = fronds if tall else young
        depth = K.SURFACE - foot
        longest = 1.4 * depth - 0.79
        which = len(self.plants)
        self.plants.append((x, d, foot, tall))
        spread = (0.20 if tall else 0.09)
        mine = []
        for j in range(count):
            long = longest * frond_share((j + rng.uniform(0.3, 0.7)) / count)
            if long < 0.7:
                continue
            a, r = rng.uniform(0, 2 * np.pi), spread * np.sqrt(rng.uniform(0, 1))
            self.frond(np.array([x + r * np.cos(a), foot, -d + r * np.sin(a)]), long, thin, which)
            mine.append((long, *self.fronds[-1][:2]))
        mine.sort()
        for (la, fa, na), (lb, fb, nb) in zip(mine[:-1], mine[1:]):     # each frond is wound round the next longer one, all the way up
            for k in range(2, na):
                other = min(int(round(k * (la / (na - 1)) / (lb / (nb - 1)))), nb - 1)
                self.ties.append((fa + k, fb + other, rng.uniform(*TIE) * (1.0 if tall else 0.5)))

    def frond(self, foot, long, thin, which):
        rng = self.rng
        links = max(3, int(np.ceil(long / LINK)))
        seg = long / links
        a = rng.uniform(0, 2 * np.pi)
        frame = np.array([np.cos(a), 0.0, np.sin(a)])
        first = self.n
        # it starts standing straight up, and along the surface with the tide where it is longer than the water is deep
        up = np.minimum(np.arange(links + 1) * seg, K.SURFACE - 0.05 - foot[1])
        along = np.arange(links + 1) * seg - up
        at = foot + up[:, None] * [0, 1, 0] + along[:, None] * self.tide
        kn, kt = 0.5 * RHO * 1.0 * STIPE * seg, 0.5 * RHO * 0.02 * np.pi * STIPE * seg
        for k in range(links + 1):
            self._node(at[k], frame, first + k - 1 if k else -1, rest=seg, mass=ROPE_MASS * seg / LINK if k else 0.0, lift=ROPE_WEIGHT * seg / LINK,
                       kind=0, kn=kn, kt=kt)
        self.fronds.append((first, links + 1, which))
        cm = long * 100
        tall = self.plants[which][3]
        more, bigger = (YOUNG_MORE, YOUNG_BIGGER) if not tall else (NEAR_MORE, NEAR_BIGGER) if self.plants[which][1] < NEAR else (1.0, 1.0)
        count = max(2, int(round((0.42 + 0.061 * cm) * BLADES_MORE * more / thin)))
        turn = rng.uniform(0, 2 * np.pi)
        for k in range(count):
            xk = (k + 0.5) / count
            if xk > 0.67 and rng.uniform() < 0.3:                       # the old blades low on a frond: torn off
                continue
            s = long * (1 - float(below_tip(xk)))                        # metres from the foot
            area = float(biggest(cm) * area_share(xk)) * thin * rng.uniform(0.45, 1.3) * 1e-4
            length = np.sqrt(area * BLADE_LONG / 0.75) * BLADE_BIGGER * bigger
            area = 0.75 * length * length / BLADE_LONG
            width = length / BLADE_LONG
            j = min(int(s / seg), links - 1)
            f = s / seg - j
            turn += np.pi + rng.normal(0.35, 0.25)                       # alternate sides, winding slowly round the rope
            stalk = 0.03 + 0.05 * length
            base = at[j] * (1 - f) + at[j + 1] * f
            t = at[j + 1] - at[j]
            t /= np.linalg.norm(t)
            e = frame - (frame @ t) * t
            e /= np.linalg.norm(e)
            out = e * np.cos(turn) + np.cross(t, e) * np.sin(turn)
            way = np.cos(FLOAT_TILT) * t + np.sin(FLOAT_TILT) * out
            face = t - (t @ way) * way
            face /= np.linalg.norm(face)
            fl = self._node(base + stalk * way, face, first + j, first + j + 1, f, stalk, FLOAT_MASS, min(FLOAT_LIFT, FLOAT_PER * area), 1,
                            0.5 * RHO * FLOAT_DRAG * 0.025 * 0.05, 0.0, turn)
            piece = area / 4
            link = length / 4
            mass = BLADE_DENSE * piece * BLADE_THICK + 0.25 * RHO * np.pi / 4 * width ** 2 * link       # with a quarter of the water a plate moves
            weight = -(BLADE_DENSE - RHO) * piece * BLADE_THICK * G
            prev = fl
            bent, wrung, beat = ARCH + rng.normal(0, 0.6 * CURL), rng.normal(0, 0.6 * WRING), rng.uniform(0, 6.28)
            firm = rng.uniform(0.5, 2.0)
            for q in range(4):
                prev = self._node(base + (stalk + (q + 1) * link) * way, face, prev, rest=link, mass=mass, lift=weight, kind=2,
                                  kn=0.5 * RHO * BLADE_CD * piece, kt=0.5 * RHO * BLADE_CF * 2 * piece, limp=firm * LIMP[0] * (LIMP[1] / LIMP[0]) ** (q / 3),
                                  curl=(bent + rng.normal(0, 0.8 * CURL)) * (0.3 if q == 0 else 1.0), wring=wrung + rng.normal(0, 0.8 * WRING),
                                  shed=beat - 1.3 * q, wide=width)
            self.blades.append((fl, width, rng.uniform(0, 1), which, self.plants[which][1] < NEAR_FLOATS))

    def done(self):
        c = self.cols
        f8 = lambda k: np.ascontiguousarray(np.array(c[k], float))
        i8 = lambda k: np.ascontiguousarray(np.array(c[k], np.int64))
        self.x, self.nrm = f8("x"), f8("nrm")
        self.v, self.old, self.att = np.zeros_like(self.x), self.x.copy(), self.x.copy()
        self.par, self.par2, self.kind = i8("par"), i8("par2"), i8("kind")
        self.pf, self.rest, self.im, self.lift, self.kn, self.kt, self.az, self.limp = (f8(k) for k in ("pf", "rest", "im", "lift", "kn", "kt", "az", "limp"))
        self.curl, self.wring, self.shed, self.wide = (f8(k) for k in ("curl", "wring", "shed", "wide"))
        self.cols = None
        tie = np.array(self.ties, float).reshape(-1, 3)
        self.ta, self.tb, self.tl = np.ascontiguousarray(tie[:, 0], np.int64), np.ascontiguousarray(tie[:, 1], np.int64), np.ascontiguousarray(tie[:, 2])
        return self


# ---------------------------------------------------------------------------------------------------------------- what is drawn

SECTIONS = 13                                                                # across a blade: three a link, and its end
_S = np.linspace(0, 1, SECTIONS)
WIDE = np.minimum(1.0, 0.3 + 3.2 * _S) * np.sqrt(1 - _S ** 5)                # a blade's width along it, base to tip, as a share of its widest: a round end


@njit(cache=True, fastmath=True)
def _unit(a):
    q = math.sqrt(a[0] * a[0] + a[1] * a[1] + a[2] * a[2])
    if q < 1e-12:
        return a
    return a / q


@njit(cache=True, fastmath=True)
def _dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


@njit(cache=True)
def draw(P, x, att, nrm, fr, bl_node, bl_wide, bl_phase, bl_vert, fl_vert, wide, thick):
    """Write every plant's points: ropes as three-sided tubes, floats as small pears, blades as ribbons with ruffled edges."""
    for f in range(fr.shape[0]):
        i0, n, v0 = fr[f, 0], fr[f, 1], fr[f, 2]
        for k in range(n):
            i = i0 + k
            a, b = max(i - 1, i0), min(i + 1, i0 + n - 1)
            t = _unit(x[b] - x[a])
            e = nrm[i] - _dot(nrm[i], t) * t
            e = _unit(e)
            g = np.cross(t, e)
            for c in range(3):
                an = 2.0943951 * c
                P[v0 + 3 * k + c] = x[i] + thick * (math.cos(an) * e + math.sin(an) * g)
    ns = wide.shape[0]
    cen = np.empty((ns, 3))
    nor = np.empty((ns, 3))
    ctl = np.empty((7, 3))
    for b in range(bl_node.shape[0]):
        fl = bl_node[b]
        w = bl_wide[b]
        # the middle line: a smooth curve by the float's end and the four ribbon nodes (it starts where the stalk ends and ends at the tip)
        ctl[0] = att[fl]
        for k in range(5):
            ctl[k + 1] = x[fl + k]
        ctl[6] = 2 * x[fl + 4] - x[fl + 3]
        for s in range(ns):
            k = min(s // 3, 3)
            u = (s - 3 * k) / 3.0
            b0, b1, b2, b3 = (1 - u) ** 3 / 6, (3 * u ** 3 - 6 * u * u + 4) / 6, (-3 * u ** 3 + 3 * u * u + 3 * u + 1) / 6, u ** 3 / 6
            cen[s] = b0 * ctl[k] + b1 * ctl[k + 1] + b2 * ctl[k + 2] + b3 * ctl[k + 3]
            # the face there: this link's, eased into the next one's or the last one's
            here = nrm[fl + k + 1]
            if u < 0.5:
                other, share = nrm[fl + max(k, 1)], 0.5 - u
            else:
                other, share = nrm[fl + min(k + 2, 4)], u - 0.5
            nor[s] = here * (1 - share) + other * (share if _dot(here, other) >= 0 else -share)
        last = nor[0]
        v0 = bl_vert[b]
        for s in range(ns):
            t = _unit(cen[min(s + 1, ns - 1)] - cen[max(s - 1, 0)])
            n_ = nor[s] if _dot(nor[s], last) >= 0 else -nor[s]
            last = n_
            side = _unit(np.cross(t, n_))
            n_ = np.cross(side, t)
            u = s / (ns - 1.0)
            half = 0.5 * w * wide[s]
            r1 = 0.30 * w * wide[s] * math.sin(6.2832 * (2.2 * u + bl_phase[b]))
            r2 = 0.30 * w * wide[s] * math.sin(6.2832 * (2.2 * u + bl_phase[b] + 0.37))
            P[v0 + 3 * s] = cen[s] - side * half + n_ * r1
            P[v0 + 3 * s + 1] = cen[s]
            P[v0 + 3 * s + 2] = cen[s] + side * half + n_ * r2
        v1 = fl_vert[b]
        if v1 >= 0:
            ax = x[fl] - att[fl]
            t = _unit(ax)
            n_ = nrm[fl + 1] - _dot(nrm[fl + 1], t) * t
            n_ = _unit(n_)
            side = np.cross(t, n_)
            mid = att[fl] + 0.62 * ax
            r = 0.011 + 0.03 * w
            P[v1] = att[fl] + 0.15 * ax
            P[v1 + 1] = x[fl]
            P[v1 + 2] = mid + r * n_
            P[v1 + 3] = mid + r * side
            P[v1 + 4] = mid - r * n_
            P[v1 + 5] = mid - r * side


def ball(c, r, squash=1.0, rough=0.0, seed=0, nu=14, nv=9):
    """A lumpy ball, for a boulder or a holdfast."""
    rng = np.random.default_rng(seed)
    v, u = np.meshgrid(np.linspace(0, np.pi, nv), np.linspace(0, 2 * np.pi, nu, endpoint=False), indexing="ij")
    d = np.stack([np.sin(v) * np.cos(u), np.cos(v) * squash, np.sin(v) * np.sin(u)], -1).reshape(-1, 3)
    lump = 1 + rough * sum(np.sin(d @ rng.normal(size=3) * rng.uniform(2, 4) + rng.uniform(0, 6)) for _ in range(4)) / 2
    i, j = np.meshgrid(np.arange(nv - 1), np.arange(nu), indexing="ij")
    a, b, cc, dd = i * nu + j, i * nu + (j + 1) % nu, (i + 1) * nu + j, (i + 1) * nu + (j + 1) % nu
    return np.asarray(c, float) + r * d * lump[:, None], np.concatenate([np.stack([a, b, dd], -1), np.stack([a, dd, cc], -1)]).reshape(-1, 3)


class Scene:
    """The forest, its water, the rock, the specks; stepped in time, and given to scene_film as one grey skin."""

    def __init__(self, seed=3, only=None):
        self.wv, self.tb, self.cur = sea()
        self.ledge = np.array([K.LEDGE_Y, K.LEDGE_RISE, K.EDGE_X, K.EDGE_RUN])       # top y = [0] - [1] z, right of x = [2] + [3] z
        fo = Forest(seed)
        places = [(p, True) for p in K.TALL] + [(p, False) for p in K.YOUNG] + [(K.FROND, False)]
        for k, ((x, d, rad, lean), tall) in enumerate(places):
            if only is not None and k not in only:
                continue
            fo.plant(x, d, K.DEEP if tall else float(K.ledge_top(x, d)), tall)
        self.f = fo.done()
        self.t = 0.0
        rng = np.random.default_rng(seed + 1)
        self.box = np.array([[-6.5, 5.5], [-1.7, 1.3], [-5.0, -0.12]])
        self.specks = np.ascontiguousarray(rng.uniform(self.box[:, 0], self.box[:, 1], (SPECKS, 3)))
        self.speck_size = rng.uniform(0.002, 0.005, SPECKS)
        self._mesh()

    # -- time
    def advance(self, seconds, dt=1 / 30):
        f = self.f
        h = dt / SUB
        for _ in range(int(round(seconds / dt)) * SUB):
            self.t += h
            step(f.x, f.v, f.old, f.att, f.nrm, f.par, f.par2, f.pf, f.rest, f.im, f.lift, f.kind, f.kn, f.kt, f.az, f.limp, self.t, h, ITER,
                 self.wv, self.tb, self.cur, K.DEEP, K.SURFACE, self.ledge, FLOAT_TILT, FLOAT_HOLD, FACE, TWIST, f.ta, f.tb, f.tl,
                 f.curl, f.wring, f.shed, f.wide, SHED, STROUHAL)
            drift(self.specks, self.t, h, self.wv, self.tb, self.cur, K.DEEP, K.SURFACE, self.box)

    def kept(self):
        feet = self.f.old[self.f.im == 0]                           # the holdfasts: the kept forest is of these plants in these places
        return Path.home() / ".cache" / "sm-aquarium-film" / f"kelp-motion-{len(self.f.x)}-{int(abs(feet).sum() * 1000)}.npz"

    def settle(self, seconds):
        """Let the forest find its lean before the first picture. A forest that stood straight up needs a minute of water for that, so the last
        run's end is kept and this one starts from it (the same plants only: the file is named for their number of nodes)."""
        f, path = self.f, self.kept()
        if path.exists():
            with np.load(path) as k:
                f.x[:], f.v[:], f.nrm[:], f.att[:], self.specks[:], self.t = k["x"], k["v"], k["nrm"], k["att"], k["specks"], float(k["t"])
                f.shed[:] = k["shed"]
            self.advance(seconds)
        else:
            self.advance(max(seconds, 70.0))
        path.parent.mkdir(parents=True, exist_ok=True)
        part = path.with_name(path.stem + ".part.npz")
        np.savez(part, x=f.x, v=f.v, nrm=f.nrm, att=f.att, specks=self.specks, t=self.t, shed=f.shed)
        part.replace(path)

    def water(self, p, t=None):
        return np.array(flow(p[0], p[1], p[2], self.t if t is None else t, self.wv, self.tb, self.cur, K.DEEP, K.SURFACE))

    # -- the skin
    def _mesh(self):
        f = self.f
        faces, cols, n = [], [], 0
        fr = []
        for first, count, which in f.fronds:
            fr.append((first, count, n))
            k = np.arange(count - 1)[:, None] * 3 + n
            for c in range(3):
                d = (c + 1) % 3
                faces.append(np.stack([k[:, 0] + c, k[:, 0] + d, k[:, 0] + 3 + d], 1))
                faces.append(np.stack([k[:, 0] + c, k[:, 0] + 3 + d, k[:, 0] + 3 + c], 1))
            cols.append(np.full((count * 3, 3), GREY["rope"]))
            n += count * 3
        self.fr = np.array(fr, np.int64).reshape(-1, 3)
        nb = len(f.blades)
        self.bl_node = np.array([b[0] for b in f.blades], np.int64)
        self.bl_wide = np.array([b[1] for b in f.blades], float)
        self.bl_phase = np.array([b[2] for b in f.blades], float)
        self.bl_plant = np.array([b[3] for b in f.blades], np.int64)
        per = 3 * SECTIONS
        self.bl_vert = n + np.arange(nb, dtype=np.int64) * per
        s = (np.arange(SECTIONS - 1)[:, None] * 3 + np.array([[0, 1, 4], [0, 4, 3], [1, 2, 5], [1, 5, 4]]).reshape(1, 12)).reshape(-1, 3)
        faces.append((self.bl_vert[:, None, None] + s[None]).reshape(-1, 3))
        shade = np.random.default_rng(9).uniform(0.8, 1.2, nb)
        cols.append(np.repeat(GREY["blade"] * shade, per)[:, None] * np.ones(3))
        n += nb * per
        has = np.array([b[4] for b in f.blades], bool)
        self.fl_vert = np.full(nb, -1, np.int64)
        self.fl_vert[has] = n + np.arange(has.sum()) * 6
        o = np.array([[0, 2, 3], [0, 3, 4], [0, 4, 5], [0, 5, 2], [1, 3, 2], [1, 4, 3], [1, 5, 4], [1, 2, 5]])
        faces.append((self.fl_vert[has][:, None, None] + o[None]).reshape(-1, 3))
        cols.append(np.full((has.sum() * 6, 3), GREY["float"]))
        n += has.sum() * 6
        self.moving = n
        still = []
        # the rock: the ledge's top and face, the forest's bed, boulders, holdfasts
        far, wide = 15.0, 17.0
        y0, y1 = K.LEDGE_Y, K.LEDGE_Y + K.LEDGE_RISE * far
        ex0, ex1 = K.EDGE_X, K.EDGE_X - K.EDGE_RUN * far
        quads = [[(ex0, y0, 0), (wide, y0, 0), (wide, y1, -far), (ex1, y1, -far)],
                 [(ex0, K.DEEP, 0), (ex0, y0, 0), (ex1, y1, -far), (ex1, K.DEEP, -far)],
                 [(-wide, K.DEEP, 0), (ex0, K.DEEP, 0), (ex1, K.DEEP, -far), (-wide, K.DEEP, -far)]]
        for q in quads:
            still.append((np.array(q, float), np.array([[0, 1, 2], [0, 2, 3]])))
        for k, (x, d, r, sunk) in enumerate(K.BOULDERS):
            still.append(ball([x, float(K.ledge_top(x, d)) + r * (1 - 2 * sunk), -d], r, 0.85, 0.10, k))
        for k, (x, d, foot, tall) in enumerate(f.plants):
            still.append(ball([x, foot + 0.04, -d], 0.24 if tall else 0.11, 0.6, 0.15, 100 + k, 10, 6))
        self.rock = []
        for p, fc in still:
            faces.append(fc + n)
            cols.append(np.full((len(p), 3), GREY["rock"]))
            self.rock.append(p)
            n += len(p)
        self.speck_vert = n
        k = np.arange(SPECKS)[:, None] * 4 + n
        faces.append(np.concatenate([k + [0, 1, 2], k + [0, 2, 3]]))
        cols.append(np.full((SPECKS * 4, 3), GREY["speck"]))
        n += SPECKS * 4
        self.P = np.zeros((n, 3))
        self.P[self.moving:self.speck_vert] = np.concatenate(self.rock)
        self.faces = np.ascontiguousarray(np.concatenate(faces), np.int64)
        self.skin = F.Plain(self.P, self.faces, np.concatenate(cols))

    def things(self):
        f = self.f
        draw(self.P, f.x, f.att, f.nrm, self.fr, self.bl_node, self.bl_wide, self.bl_phase, self.bl_vert, self.fl_vert, WIDE, STIPE * 0.9)
        r = self.speck_size[:, None]
        k = self.speck_vert + np.arange(SPECKS) * 4
        for c, (dx, dy) in enumerate(((-1, 0), (0, -1), (1, 0), (0, 1))):
            self.P[k + c] = self.specks + r * [dx, dy, 0]
        return [(self.skin, self.P, np.eye(3))]


# ---------------------------------------------------------------------------------------------------------------- the picture

C_LOSS = -np.log(0.02) / SIGHT
WATER = F.Water(np.full(3, 1.0), np.full(3, 0.30), np.full(3, C_LOSS))


def linear(g):
    """A screen grey (0..1) as light."""
    g = np.asarray(g, float)
    return np.where(g <= 0.04045, g / 12.92, ((g + 0.055) / 1.055) ** 2.4)


def panes():
    """Both TVs at life size with the room's own eye (the layout's numbers, from the room's record)."""
    ws = K.panes()
    w = ws[SCREENS[0]]
    back = float(w["eye"][2])
    drop = float((w["lr"][1] + w["ul"][1]) / 2 - w["eye"][1])
    p = room.panes(scale=1.0, eye_back=back, eye_drop=drop)
    return {s: p[s] for s in SCREENS}


def background(size, t, pane):
    """The water's own light, brighter upward, and the sea's surface where a sight line reaches it: a band of moving light."""
    nx, ny = size
    u, v = np.meshgrid((np.arange(nx) + .5) / nx, 1 - (np.arange(ny) + .5) / ny)
    o = pane["ll"] + u[..., None] * (pane["lr"] - pane["ll"]) + v[..., None] * (pane["ul"] - pane["ll"])
    d = o - pane["eye"]
    back = np.linalg.norm(d, axis=-1)
    d /= back[..., None]
    veil = 0.60 + 0.34 * np.clip(d[..., 1] / 0.25 + 0.35, 0, 1)
    with np.errstate(divide="ignore", invalid="ignore"):
        ts = np.where(d[..., 1] > 1e-6, (K.SURFACE - o[..., 1]) / np.maximum(d[..., 1], 1e-6), 1e9)
    seen = ts + back < K.SURFACE_SEEN
    hit = o + np.minimum(ts, 100.0)[..., None] * d
    ripple = 0.5 + 0.25 * np.sin(2.1 * hit[..., 0] + 0.9 * t) * np.sin(2.7 * hit[..., 2] - 0.6 * t) + 0.25 * np.sin(5.3 * hit[..., 0] - 3.1 * hit[..., 2] + 1.3 * t)
    keep = np.exp(-C_LOSS * np.minimum(ts, 200.0))
    glow = np.where(seen, np.exp(-0.5 * C_LOSS * np.minimum(ts, 200.0)) * (0.75 + 0.5 * ripple), 0.0)
    img = np.clip(veil * (1 - np.where(seen, keep, 0.0)) + np.where(seen, 0.5 * glow * keep ** 0.3, 0.0), 0, 1)
    one = np.ones(3)
    return linear(img)[..., None] * one, linear(veil)[..., None] * one


def rim(size, pane):
    """The window's edge: rounded corners of 5 cm and a light line of 8 mm. -> (where it is black, where it is the line)."""
    nx, ny = size
    u, v = np.meshgrid((np.arange(nx) + .5) / nx, (np.arange(ny) + .5) / ny)
    ex, ey = np.minimum(u, 1 - u) * pane["width"], np.minimum(v, 1 - v) * pane["height"]
    corner = (ex < 0.05) & (ey < 0.05)
    inside = np.where(corner, 0.05 - np.hypot(0.05 - ex, 0.05 - ey), np.minimum(ex, ey))
    return inside < 0, (inside >= 0) & (inside < 0.008)


def shot(scene, pane, size, edge=None):
    """One TV's picture now, grey."""
    pic = F.picture(scene.things(), pane, scene.t, background, WATER, size)
    g = pic.astype(np.float32).mean(2)
    if edge is None:
        edge = rim(size, pane)
    g[edge[1]] = 235
    g[edge[0]] = 0
    return g.astype(np.uint8)


def both(scene, ps, size, edges=None, gap=16):
    a, b = (shot(scene, ps[s], size, None if edges is None else edges[s]) for s in SCREENS)
    return np.concatenate([a, np.full((size[1], gap), 20, np.uint8), b], 1)


# ---------------------------------------------------------------------------------------------------------------- the commands

def _label(sheet, cells, cols, cw, ch, lab, text, gap=6, top=0):
    from PIL import ImageDraw, ImageFont
    font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", max(13, cw // 24))
    dr = ImageDraw.Draw(sheet)
    for k, im in enumerate(cells):
        x, y = (k % cols) * (cw + gap), top + (k // cols) * (ch + lab)
        sheet.paste(im, (x, y))
        dr.text((x + 6, y + ch + 3), text(k), fill=(235, 235, 235), font=font)


def frames(scene, pane, size, n, every):
    """n pictures of one TV, `every` seconds apart, from now."""
    from PIL import Image
    edge = rim(size, pane)
    out = []
    for k in range(n):
        if k:
            scene.advance(every, every / max(1, round(every * 30)))
        out.append(Image.fromarray(shot(scene, pane, size, edge)).convert("RGB"))
    return out


def sheet_of(cells, cols, text, lab=None):
    from PIL import Image
    cw, ch = cells[0].size
    lab = max(13, cw // 24) + 10 if lab is None else lab
    rows = -(-len(cells) // cols)
    sheet = Image.new("RGB", (cols * cw + (cols - 1) * 6, rows * (ch + lab)), (16, 16, 16))
    _label(sheet, cells, cols, cw, ch, lab, text)
    return sheet


def film_frames(path, t0, every, n, cw):
    from PIL import Image
    with tempfile.TemporaryDirectory() as d:
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-threads", "1", "-ss", f"{t0:.3f}", "-i", str(path), "-an", "-vf",
                        f"fps={1 / every:.6f}:start_time=0:round=down,scale={cw}:-2", "-frames:v", str(n), "-q:v", "3", f"{d}/%03d.jpg"], check=True)
        return [Image.open(f).convert("RGB").copy() for f in sorted(Path(d).glob("*.jpg"))]


def crop_to(im, box, size):
    """A part of a picture (fractions left, top, right, bottom), at `size`."""
    from PIL import Image
    w, h = im.size
    return im.crop((int(box[0] * w), int(box[1] * h), int(box[2] * w), int(box[3] * h))).resize(size, Image.LANCZOS)


def trace(scene, seconds=21.6):
    """Numbers, without drawing: the near plant's rope by height against the water beside it, and what its blades do."""
    f = scene.f
    first, count, _ = max((fr for fr in f.fronds if fr[2] == 0), key=lambda fr: fr[1])
    rope = np.arange(first, first + count)
    blades = [b[0] for b in f.blades if b[3] == 0 and -1.0 < f.x[b[0], 1] < 1.0]
    pane = panes()[SCREENS[0]]
    eye = pane["eye"]
    rows, t0 = [], scene.t
    steps = int(seconds * 15)
    for k in range(steps):
        scene.advance(1 / 15, 1 / 30)
        x = f.x[rope]
        u = np.array([scene.water(p)[:3] for p in x])
        base, tip = f.x[blades], f.x[np.array(blades) + 4]
        way = tip - base
        way /= np.linalg.norm(way, axis=1)[:, None]
        rel = np.array([scene.water(p)[:3] for p in base]) - f.v[blades]
        rows.append((x[:, 0].copy(), u[:, 0].copy(), f.v[rope, 0].copy(), way[:, 1].mean(), way[:, 0].mean(), np.linalg.norm(rel, axis=1).mean(),
                     np.abs((f.nrm[np.array(blades) + 2] @ (eye - base.mean(0)) / np.linalg.norm(eye - base.mean(0)))).mean()))
    X, U, V = (np.array([r[k] for r in rows]) for k in range(3))
    h = f.x[rope, 1] - K.DEEP
    def swing(a):                                  # the to and fro alone: what is left when the steady drift is taken off
        k = np.arange(len(a))[:, None]
        return a - (a.mean(0) + (k - k.mean()) * ((a - a.mean(0)) * (k - k.mean())).sum(0) / ((k - k.mean()) ** 2).sum())
    X = swing(X)
    travel = X.max(0) - X.min(0)
    water = swing(np.cumsum(U, 0) / 15)
    wtravel = water.max(0) - water.min(0)
    turn = X[: int(7.2 * 15) + 1].argmax(0) / 15
    free = np.flatnonzero(f.im > 0)
    each = np.linalg.norm(f.x[free] - np.where(f.par2[free, None] >= 0, f.att[free], f.x[f.par[free]]), axis=1) / f.rest[free]
    stretch, worst = each.max(), free[each.argmax()]
    print(f"the most stretched link: a {('rope', 'float', 'ribbon')[f.kind[worst]]} at {np.round(f.x[worst], 2)}; links over 5 % long: {(each > 1.05).sum()} of {len(each)}")
    print(f"nodes {len(f.x)}, fronds {len(f.fronds)}, blades {len(f.blades)}, plants {len(f.plants)}; the near plant's longest frond: {count} nodes")
    print("height over the bed (m), the rope's travel side to side (m), the water's there (m), when it is furthest right (s):")
    for i in range(0, count, 2):
        print(f"   {h[i]:5.2f}   {travel[i]:5.2f}   {wtravel[i]:5.2f}   {turn[i]:5.2f}")
    mid = np.argmin(np.abs(f.x[rope, 1]))
    depth = -f.x[rope[mid], 2]
    on_glass = travel[mid] * eye[2] / (eye[2] + depth) / pane["width"]
    print(f"at the TV's height the rope travels {travel[mid]:.2f} m, {on_glass:.1%} of the left TV's width (the film's near column: about 7 %)")
    print(f"fastest the rope moves there {np.abs(V[:, mid]).max():.2f} m/s; the water {np.abs(U[:, mid]).max():.2f} m/s; a link's worst stretch {stretch - 1:+.1%}")
    print("every 0.4 s: the rope's speed to the right there, the water's, the blades' mean rise (1 up, -1 hanging), their mean lean right, water past the blades (m/s), share of face shown:")
    for k in range(0, steps, 6):
        r = rows[k]
        print(f"   {k / 15:5.1f}  {r[2][mid]:+.2f}  {r[1][mid]:+.2f}  {r[3]:+.2f}  {r[4]:+.2f}  {r[5]:.3f}  {r[6]:.2f}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("what", choices=("trace", "sheet", "still", "compare", "film"))
    ap.add_argument("--out", default="")
    ap.add_argument("--width", type=int, default=0, help="pixels across one TV")
    ap.add_argument("--warm", type=float, default=14.4, help="seconds the forest moves before the first picture, on from where the last run left it")
    ap.add_argument("--fresh", action="store_true", help="forget where the last run left the forest: it starts standing straight up, and moves for 70 s first")
    ap.add_argument("--seconds", type=float, default=20.0)
    ap.add_argument("--fps", type=int, default=30)
    ap.add_argument("--every", type=float, default=1 / 3)
    ap.add_argument("--n", type=int, default=12)
    ap.add_argument("--screen", default=SCREENS[0])
    ap.add_argument("--crop", default="", help="left,top,right,bottom as fractions of the TV: a part of the picture, for a close look")
    ap.add_argument("--film-crop", default="", help="the same for the film's frames")
    ap.add_argument("--film", default=str(workspace() / "assets" / "kelp" / "references" / "film-lnP38P34_vw-33m20s-34m00s.mp4"))
    ap.add_argument("--film-at", type=float, default=1.3, help="seconds into the kept film where its twelve frames start (33:21.3)")
    ap.add_argument("--only", default="", help="plants by number (0 is the near column), for a quick look")
    a = ap.parse_args()
    began = time.time()
    scene = Scene(only=[int(k) for k in a.only.split(",")] if a.only else None)
    ps = panes()
    t0 = scene.t
    if a.fresh and scene.kept().exists():
        scene.kept().unlink()
    if not a.fresh and scene.kept().exists():
        t0 = float(np.load(scene.kept())["t"])
    scene.settle(a.warm)
    print(f"{len(scene.f.x)} nodes, {len(scene.f.blades)} blades, {len(scene.faces)} triangles; the water's clock at {scene.t:.0f} s, {scene.t - t0:.0f} s of it now, in {time.time() - began:.0f} s", flush=True)
    stamp = lambda k: f"{k * a.every:4.1f} s"
    if a.what == "trace":
        return trace(scene, a.seconds)
    if a.what == "still":
        from PIL import Image
        w = a.width or 640
        out = a.out or str(renders() / "kelp_motion_still.jpg")
        Image.fromarray(both(scene, ps, (w, w * 9 // 16))).save(out, quality=90)
        return print(out)
    if a.what in ("sheet", "compare"):
        w = a.width or 480
        size = (w, w * 9 // 16)
        big = size if not a.crop else (size[0] * 2, size[1] * 2)
        cells = frames(scene, ps[a.screen], big, a.n, a.every)
        if a.crop:
            cells = [crop_to(c, [float(v) for v in a.crop.split(",")], size) for c in cells]
        ours = sheet_of(cells, 4, stamp)
        if a.what == "compare":
            from PIL import Image
            theirs = film_frames(a.film, a.film_at, a.every, a.n, 1280)
            theirs = [crop_to(c, [float(v) for v in a.film_crop.split(",")], size) if a.film_crop else c.resize(size, Image.LANCZOS) for c in theirs]
            top = sheet_of(theirs, 4, lambda k: f"the film, {k * a.every:4.1f} s")
            sheet = Image.new("RGB", (top.width, top.height + ours.height + 10), (16, 16, 16))
            sheet.paste(top, (0, 0))
            sheet.paste(ours, (0, top.height + 10))
            ours = sheet
        out = a.out or str(renders() / f"kelp_motion_{a.what}.jpg")
        ours.save(out, quality=88)
        return print(out, ours.size, f"{time.time() - began:.0f} s")
    w = a.width or 960
    size = (w, w * 9 // 16)
    out = a.out or str(renders() / "kelp_motion.mp4")
    edges = {s: rim(size, ps[s]) for s in SCREENS}
    film = F.Film(out, (2 * w + 16, size[1]), a.fps)
    for k in range(int(round(a.seconds * a.fps))):
        if k:
            scene.advance(1 / a.fps, 1 / a.fps)
        film.add(np.repeat(both(scene, ps, size, edges)[..., None], 3, 2))
        if k % 30 == 0:
            print(f"   {k / a.fps:5.1f} s drawn, {time.time() - began:.0f} s", flush=True)
    film.close()
    print(out)


if __name__ == "__main__":
    main()
