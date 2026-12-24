"""The big tank's schooling fish (trevally): a few dozen, each steering by what is near it. Nothing leads them and nothing places them.

A fish knows only: its few nearest neighbours (it keeps a body length or two from them, turns the way they point and stays among them), the
fish it can see further off (it drifts back to them), the way round the tank that its kind takes (jacks in a big tank mill round it, all one
way), the height and the width of round it likes just now (both drift, each fish's own), the walls, the sand and the surface (it turns along
them), and the big animals (it keeps a berth from their true outlines, wider from a shark, and from where one is about to be). So the school
stretches, parts round a manta and closes again by itself. A golden trevally may, for a while and when it feels like it, keep station by a
big animal's head, as pilots do. No fish knows where the TVs are, and the big animals do not know the school at all: it keeps out of their way.

Three parts, kept apart on purpose (owner, 24 Dec: animals move only by their own propulsion; aquarium/service/world/swim.py is to carry them):
  School.wants    what each fish WANTS: a heading, a speed and a depth. All the rules are here; it knows nothing of how a fish moves.
  Bodies          the fish as bodies that move only by what they do (the swimming core, swim.py; the trevally's pieces and reflexes are
                  aquarium/tools/bigtank_jack_swim.py): the three wishes become a turning rate, a speed to beat for and a slope; the water
                  answers. Used when the tank's "propel" says "school" (or "body"); the record's phase, amp and bend are then the spine's own.
  advance         without that switch: a fish's place and heading follow its wants directly. Thin and plain: wants in, state out.
  the last resort glass, back and side walls, sand, surface and the big animals' outlines, for a fish that steering did not turn in time: a
                  stop (School.limits) under `advance`, a springy push on its snout or tail tip (`_press`) on its own body. It should hardly
                  ever act: every time it begins is counted (`touched`), per fish-minute in `report`.
Nothing else moves a fish: keeping apart and keeping clear are steering, in time.

Every number is the scene row's (aquarium/scene/big-tank.json, `make: "school"`); this file holds none of the tank's. State is arrays, one
row a fish. The two inner loops (who is near whom; how far a fish is from an outline) are compiled (numba, kept on disk beside this file
and made ready when a school is built: the first time after a change here takes some seconds to a minute,
`python -m aquarium.service.world.bigtank_school SCENE.json` does it ahead). Frame and wire record: aquarium/service/world/bigtank.py.
"""
from __future__ import annotations

import math

import numpy as np
from numba import njit

from aquarium.service import protocol as P

ROOM = (-10.5, 10.5, -15.0)  # the water's walls: left, right, back (the glass is z = 0). What a school has until the world sets `School.room`
THINK = 3                # steps between a fish's looks about it: 20 times a second. Which step of the three: School.look (`meet` staggers schools)
BACK = 0.02              # metres at a time (20 times a second) that a fish beyond a wall is eased back
SOON = 0.5               # seconds a fish looks ahead for its neighbours' skins (`_flock`)
PART = 0.25              # m/s: how fast two fish whose skins all but touch are eased apart (`_part`), when they are moved along their paths
SQUEEZE = (5.0, 8.0)      # the same as a push on the bodies, for fish on their own (Bodies): m/s2 where they touch, and m/s2 for each m/s they close at
ROUGH = 12                 # every so many of an outline's points make the rough one a fish looks at first (`_berth`)
BRUTE = 96                 # a school up to this many looks through all its fish for its neighbours; a bigger one by cubes of water (`_flock`)


def members(row: dict, seed: int) -> tuple[np.ndarray, np.ndarray]:
    """Each fish's skin and length, the same for the cast's roster and for the world."""
    n = row["count"]
    rng = np.random.default_rng([seed, 3, row["id"]])
    length = rng.uniform(*row["length"], n)
    variant = np.zeros(n, int)
    if len(row.get("variants", ())) > 1:
        variant[:int(round(n * row.get("golden", 0.0)))] = 1
    return variant, length


def beat(length: np.ndarray, row: dict) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Tail beats a second as (at rest, the least speed that raises it, beats per m/s above that), per fish: the trevally's own rule
    (aquarium/tools/bigtank_jack.hertz, read at three speeds: it is a straight line above a least speed). Without that file: the row's
    `beat_hz` at 0.5 m/s, in proportion to speed."""
    try:
        from aquarium.tools.bigtank_jack import hertz
    except ImportError:
        return np.zeros(len(length)), np.zeros(len(length)), np.full(len(length), row.get("beat_hz", 2.5) / .5)
    f0, f2, f3 = (np.array([hertz(v, m) for m in length]) for v in (0.0, 2.0, 3.0))
    slope = f3 - f2
    return f0, 2.0 - (f2 - f0) / slope, slope


def _noted(most: int) -> tuple:
    """Room for `most` fish near something at a look: which fish, its nearest point, the way out, that thing's drift, how near is too near."""
    return np.zeros(most, np.int64), np.zeros((most, 3)), np.zeros((most, 3)), np.zeros((most, 3)), np.zeros(most)


def meet(schools: list) -> None:
    """The schools of one tank, once all are built: each learns of the others it has a berth for (its row's `berth` and `fear`, by the other's
    species name; no entry: it does not see that school), and they look about them on different steps, so their looks' costs do not add."""
    for k, s in enumerate(schools):
        s.look = (1 + k) % THINK
        s.others = [(o, max(float(s.row["berth"][o.row["name"]]), s.hard + .05), float(s.row["fear"].get(o.row["name"], 0.0)))
                    for o in schools if o is not s and o.row["name"] in s.row["berth"]]
        most = s.n * (max(len(s.berth), 1) + len(s.others))
        s._near = _noted(most)


def pivot() -> float:
    """Where a fish's own origin lies along it, from the snout (what it turns about: the trevally's mesh says)."""
    try:
        from aquarium.tools.bigtank_jack import PIVOT
        return float(PIVOT)
    except ImportError:
        return 0.5


@njit(cache=True)
def _flock(p, f, speed, fore, aft, wide, deep, apart, w_skin, reach, see2, k, o_apart, o_align, o_among, o_far, o_seen, o_known, o_near):
    """For each fish, from its k nearest: the push apart (the nearer the much harder), the way they point and the way to their middle (those
    within `reach`, and how many those are); and the sum of the places of all it can see (within sqrt(see2)) with their number.
    The push apart is two: between middles (`apart`: the school's spacing), and between skins. The second looks ahead: where the two bodies will
    stand when they are nearest within SOON seconds as both now swim (now, if they are parting), from the nearest places on their lines (snout to
    tail tip, f the way each points), less each body's half thickness that way (wide, deep: its width and its depth); it grows as the water
    left between them falls under a body width and a half, and the sooner that is the harder. Two fish in line astern have their middles a length
    apart and their skins touching, and two that cross are far apart until they are not: only the second push sees either."""
    n = p.shape[0]
    bd, bj = np.empty(k), np.empty(k, np.int64)
    # the fish by the cube of water each is in, so that a fish looks for its neighbours round about it and not through the whole school
    h, lo, dim = 1e9, np.zeros(3), np.ones(3, np.int64)
    if n > BRUTE:
        h = 1.3 * apart.mean()
        for c in range(3):
            lo[c] = p[:, c].min()
            dim[c] = min(int((p[:, c].max() - lo[c]) / h) + 1, 64)
    cell, first, order = np.empty(n, np.int64), np.zeros(dim[0] * dim[1] * dim[2] + 1, np.int64), np.empty(n, np.int64)
    for i in range(n):
        x, y, z = (min(int((p[i, 0] - lo[0]) / h), dim[0] - 1), min(int((p[i, 1] - lo[1]) / h), dim[1] - 1), min(int((p[i, 2] - lo[2]) / h), dim[2] - 1)) if n > BRUTE else (0, 0, 0)
        cell[i] = (x * dim[1] + y) * dim[2] + z
        first[cell[i] + 1] += 1
    for c in range(1, len(first)):
        first[c] += first[c - 1]
    fill = first.copy()
    for i in range(n):
        order[fill[cell[i]]] = i
        fill[cell[i]] += 1
    every = max(n // BRUTE, 1)                                           # where the school is: from every fish, or a sample of a big one
    far_r = max(dim[0], max(dim[1], dim[2]))
    for i in range(n):
        for c in range(k):
            bd[c], bj[c] = 1e18, -1
        cx, rest = cell[i] // (dim[1] * dim[2]), cell[i] % (dim[1] * dim[2])
        cy, cz = rest // dim[2], rest % dim[2]
        r = 0
        while r <= far_r and (r == 0 or bd[k - 1] > ((r - 1) * h) ** 2):  # cube by cube outward, until none further off can be nearer
            for gx in range(max(cx - r, 0), min(cx + r, dim[0] - 1) + 1):
                for gy in range(max(cy - r, 0), min(cy + r, dim[1] - 1) + 1):
                    side = abs(gx - cx) == r or abs(gy - cy) == r
                    for gz in range(max(cz - r, 0), min(cz + r, dim[2] - 1) + 1):
                        if not side and abs(gz - cz) != r:
                            continue
                        g = (gx * dim[1] + gy) * dim[2] + gz
                        for q in range(first[g], first[g + 1]):
                            j = order[q]
                            if j == i:
                                continue
                            dx, dy, dz = p[i, 0] - p[j, 0], p[i, 1] - p[j, 1], p[i, 2] - p[j, 2]
                            d2 = dx * dx + dy * dy + dz * dz
                            if d2 < bd[k - 1]:
                                c = k - 1
                                while c > 0 and bd[c - 1] > d2:
                                    bd[c], bj[c] = bd[c - 1], bj[c - 1]
                                    c -= 1
                                bd[c], bj[c] = d2, j
            r += 1
        sx = sy = sz = 0.0
        seen = 0
        for j in range(i % every, n, every):
            dx, dy, dz = p[i, 0] - p[j, 0], p[i, 1] - p[j, 1], p[i, 2] - p[j, 2]
            if j != i and dx * dx + dy * dy + dz * dz < see2:
                sx, sy, sz, seen = sx + p[j, 0], sy + p[j, 1], sz + p[j, 2], seen + 1
        for c in range(k):
            o_near[i, c] = bj[c]
        ax = ay = az = lx = ly = lz = mx = my = mz = 0.0
        known = 0
        for c in range(k):
            j = bj[c]
            if j < 0:
                continue
            d = math.sqrt(bd[c])
            dx, dy, dz = p[i, 0] - p[j, 0], p[i, 1] - p[j, 1], p[i, 2] - p[j, 2]
            near = min(max(apart[i] / max(d, .05) - 1.0, 0.0), 6.0) / max(d, 1e-6)
            ax, ay, az = ax + dx * near, ay + dy * near, az + dz * near
            rx, ry, rz = speed[i] * f[i, 0] - speed[j] * f[j, 0], speed[i] * f[i, 1] - speed[j] * f[j, 1], speed[i] * f[i, 2] - speed[j] * f[j, 2]
            when = min(max(-(dx * rx + dy * ry + dz * rz) / max(rx * rx + ry * ry + rz * rz, 1e-6), 0.0), SOON)
            ex, ey, ez = dx + rx * when, dy + ry * when, dz + rz * when  # from the other to it, then
            b = f[i, 0] * f[j, 0] + f[i, 1] * f[j, 1] + f[i, 2] * f[j, 2]
            ci = f[i, 0] * ex + f[i, 1] * ey + f[i, 2] * ez
            cj = f[j, 0] * ex + f[j, 1] * ey + f[j, 2] * ez
            den = 1.0 - b * b
            s = min(max((b * cj - ci) / den, -aft[i]), fore[i]) if den > 1e-6 else 0.0
            t = min(max(b * s + cj, -aft[j]), fore[j])
            s = min(max(b * t - ci, -aft[i]), fore[i])
            vx, vy, vz = ex + s * f[i, 0] - t * f[j, 0], ey + s * f[i, 1] - t * f[j, 1], ez + s * f[i, 2] - t * f[j, 2]
            g = math.sqrt(vx * vx + vy * vy + vz * vz)
            up = abs(vy) / max(g, 1e-4)                                  # a body is deeper than it is wide: one above another needs more room
            water = g - .5 * (wide[i] + wide[j] + up * (deep[i] - wide[i] + deep[j] - wide[j]))
            room = .75 * (wide[i] + wide[j])
            if w_skin > 0 and water < room:
                if g < .02:                                              # line on line: each to its own right, as the shader's right is (-f.z, 0, f.x)
                    vx, vy, vz, g = -f[i, 2], 0.0, f[i, 0], 1.0
                skin = w_skin * (1.0 - max(water, 0.0) / room) * (1.0 - .6 * when / SOON) / g
                ax, ay, az = ax + vx * skin, ay + vy * skin, az + vz * skin
            if d < reach:
                lx, ly, lz = lx + f[j, 0], ly + f[j, 1], lz + f[j, 2]
                mx, my, mz = mx - dx, my - dy, mz - dz
                known += 1
        kk = max(known, 1)
        o_apart[i, 0], o_apart[i, 1], o_apart[i, 2] = ax, ay, az
        o_align[i, 0], o_align[i, 1], o_align[i, 2] = lx / kk, ly / kk, lz / kk
        o_among[i, 0], o_among[i, 1], o_among[i, 2] = mx / kk / reach, my / kk / reach, mz / kk / reach
        o_far[i, 0], o_far[i, 1], o_far[i, 2] = sx, sy, sz
        o_seen[i], o_known[i] = seen, known


@njit(cache=True)
def _part(p, v, f, fore, aft, wide, deep, near, ease, stop, out):
    """What steering left too near: the way out for each fish from its neighbours (`near`: as last found) whose skins are within a body width of
    its own, the more the nearer: `ease` where they touch, and `stop` times the speed at which the two are closing there. Two bodies closing on
    each other press the water out from between them, and it presses back. v: velocities (its first three columns)."""
    for i in range(p.shape[0]):
        ox = oy = oz = 0.0
        for c in range(near.shape[1]):
            j = near[i, c]
            if j < 0:
                break
            dx, dy, dz = p[i, 0] - p[j, 0], p[i, 1] - p[j, 1], p[i, 2] - p[j, 2]
            reach = max(fore[i], aft[i]) + max(fore[j], aft[j]) + deep[i] + deep[j]
            if dx * dx + dy * dy + dz * dz > reach * reach:
                continue
            b = f[i, 0] * f[j, 0] + f[i, 1] * f[j, 1] + f[i, 2] * f[j, 2]
            ci = f[i, 0] * dx + f[i, 1] * dy + f[i, 2] * dz
            cj = f[j, 0] * dx + f[j, 1] * dy + f[j, 2] * dz
            den = 1.0 - b * b
            s = min(max((b * cj - ci) / den, -aft[i]), fore[i]) if den > 1e-6 else 0.0
            t = min(max(b * s + cj, -aft[j]), fore[j])
            s = min(max(b * t - ci, -aft[i]), fore[i])
            vx, vy, vz = dx + s * f[i, 0] - t * f[j, 0], dy + s * f[i, 1] - t * f[j, 1], dz + s * f[i, 2] - t * f[j, 2]
            g = math.sqrt(vx * vx + vy * vy + vz * vz)
            up = abs(vy) / max(g, 1e-4)
            room = .5 * (wide[i] + wide[j])
            water = g - room - .5 * up * (deep[i] - wide[i] + deep[j] - wide[j])
            if water < room:
                if g < 1e-3:                                             # line on line: each to its own right
                    vx, vy, vz, g = -f[i, 2], 0.0, f[i, 0], 1.0
                vx, vy, vz = vx / g, vy / g, vz / g
                closing = max(-((v[i, 0] - v[j, 0]) * vx + (v[i, 1] - v[j, 1]) * vy + (v[i, 2] - v[j, 2]) * vz), 0.0)
                push = min(1.0 - water / room, 1.0) * (ease + stop * closing)
                ox, oy, oz = ox + vx * push, oy + vy * push, oz + vz * push
        out[i, 0], out[i, 1], out[i, 2] = ox, oy, oz


@njit(cache=True)
def _nearest(q, H, step):
    """How far the nearest of H's points (every `step`-th) is from q, and which."""
    best, bj = 1e18, 0
    for j in range(0, H.shape[0], step):
        dx, dy, dz = q[0] - H[j, 0], q[1] - H[j, 1], q[2] - H[j, 2]
        d2 = dx * dx + dy * dy + dz * dz
        if d2 < best:
            best, bj = d2, j
    return math.sqrt(best), bj


@njit(cache=True)
def _berth(p, vel, fore, aft, H, rough, cover, apos, avel, reach2, host, j, berth, hard, weight, fear, lead, stop, avoid, alarm, n_idx, n_at, n_away, n_drift, n_stop, m, least):
    """One big animal (its outline H, where it is and how it moves) against every fish within reach: the push away from the nearest point
    of its outline now, and from the nearest as they will stand to each other `lead` seconds on, and outward from the line it travels along (a fish
    over a manta's wing goes out past the tip, not only up); a shark frightens, and any skin within about a metre makes a fish quicken. A pilot keeps only a
    little clear of its own host. Distances are from the skin to the nearest part of the fish: its snout or its tail tip if that points there. Each fish in reach is noted for `_stop` (which, its nearest point, the way out, the animal's drift), from
    place m on; returns the new count. rough, cover: a few of H's points, and how far any of H's is from the nearest of them. least[0]: the least distance found, skin to fish."""
    q2 = np.empty(3)
    out = np.empty(3)
    an = max(math.sqrt(avel[0] ** 2 + avel[1] ** 2 + avel[2] ** 2), 1e-6)
    for i in range(p.shape[0]):
        rx, ry, rz = p[i, 0] - apos[0], p[i, 1] - apos[1], p[i, 2] - apos[2]
        if rx * rx + ry * ry + rz * rz >= reach2:
            continue
        on = (rx * avel[0] + ry * avel[1] + rz * avel[2]) / an          # outward from the line the animal travels along: the way out from over or under it
        out[0], out[1], out[2] = rx - on * avel[0] / an, ry - on * avel[1] / an, rz - on * avel[2] / an
        on = math.sqrt(out[0] ** 2 + out[1] ** 2 + out[2] ** 2)
        for c in range(3):
            q2[c] = p[i, c] + (vel[i, c] - avel[c]) * lead
        mine = host[i] == j
        b = hard + .5 if mine else berth
        care = b + max(fore[i], aft[i]) + cover                          # by the rough outline first: most fish are nowhere near, now or soon
        if _nearest(p[i], rough, 1)[0] > care and _nearest(q2, rough, 1)[0] > care:
            continue
        now, at = _nearest(p[i], H, 1)
        soon, at2 = _nearest(q2, H, 2)
        sp = max(math.sqrt(vel[i, 0] ** 2 + vel[i, 1] ** 2 + vel[i, 2] ** 2) * max(now, 1e-6), 1e-9)
        c = -(vel[i, 0] * (p[i, 0] - H[at, 0]) + vel[i, 1] * (p[i, 1] - H[at, 1]) + vel[i, 2] * (p[i, 2] - H[at, 2])) / sp       # 1: its snout points at the skin
        ext = max(fore[i] * c, -aft[i] * c, 0.0)
        least[0] = min(least[0], now - ext)
        s0 = min(max((b - (now - ext)) / (b - hard), 0.0), 2.0)
        s1 = min(max((b - (soon - ext)) / (b - hard), 0.0), 1.5)
        for c in range(3):
            away = (p[i, c] - H[at, c]) / max(now, 1e-6)
            aside = (q2[c] - H[at2, c]) / max(soon, 1e-6)
            avoid[i, c] += weight * (away * (s0 * s0 + s0) + aside * s1 + (.7 * (s0 + s1) * out[c] / on if on > .2 else 0.0))
            n_at[m, c], n_away[m, c], n_drift[m, c] = H[at, c], away, avel[c]
        if not mine:
            alarm[i] = max(alarm[i], fear * min(max(s0, s1), 1.0))
        if fear > 0 or mine:
            alarm[i] = max(alarm[i], min(max((max(s0, s1) - .4) / .4, 0.0), 1.0))   # any skin that near, its own host's too: it quickens to get clear
                                                                         # (not from what it has no fear of at all: a trevally among fusiliers)
        n_idx[m], n_stop[m] = i, stop                                   # (`stop`: where the last resort holds a fish off this one)
        m += 1
    return m


@njit(cache=True)
def _wish(p, f, apart, align, among, far, seen, known, avoid, alarm, level, wide, stray, noise, host, target, pace, way, cruise, K, dt, yaw, depth, speed):
    """Every fish's three wishes from what it has gathered: see School.wants. K: the row's numbers (School.__init__ lays them out)."""
    (cx, cz, ra, rb, sense, w_round, w_align, w_together, w_apart, w_stray, w_level, loose, turn, x0, x1, z0, z1, y0, y1, rise, burst, pull,
     l_lo, l_hi, r_lo, r_hi, tau) = K
    n = p.shape[0]
    mx = my = mz = 0.0
    for i in range(n):
        mx, my, mz = mx + p[i, 0] / n, my + p[i, 1] / n, mz + p[i, 2] / n
    k = dt / tau
    lo = np.array([x0, y0, z0])
    hi = np.array([x1, y1, z1])
    room = np.array([turn, .6 * turn, turn])
    w = np.empty(3)
    for i in range(n):
        # its own wanderings: the height and the width of round it likes, its heading and its height
        level[i] = min(max(level[i] + k * (.5 * (l_lo + l_hi) - level[i]) + math.sqrt(2 * k) * .3 * (l_hi - l_lo) * noise[i, 0], l_lo), l_hi)
        wide[i] = min(max(wide[i] + k * (.5 * (r_lo + r_hi) - wide[i]) + math.sqrt(2 * k) * .3 * (r_hi - r_lo) * noise[i, 1], r_lo), r_hi)
        for c in range(2):
            stray[i, c] += -stray[i, c] * dt / 1.5 + math.sqrt(2 * dt / 1.5) * noise[i, 2 + c]
        x, y, z = p[i, 0], p[i, 1], p[i, 2]
        # the fish it can see (none: where the school was): full pull only from `loose` metres off, unless it has no neighbour at all
        if seen[i] > 0:
            fx, fy, fz = far[i, 0] / seen[i] - x, far[i, 1] / seen[i] - y, far[i, 2] / seen[i] - z
        else:
            fx, fy, fz = mx - x, my - y, mz - z
        fn = max(math.sqrt(fx * fx + fy * fy + fz * fz), loose if known[i] > 0 else 1e-6)
        fx, fy, fz = fx / fn + among[i, 0], fy / fn + among[i, 1], fz / fn + among[i, 2]
        # its kind's way round the tank, on the round it likes just now
        a, b = ra * wide[i], rb * wide[i]
        q = math.atan2((z - cz) / b, (x - cx) / a) + sense * .45
        tx, tz = cx + a * math.cos(q) - x, cz + b * math.sin(q) - z
        tn = max(math.sqrt(tx * tx + tz * tz), 1e-9)
        w[0] = w_round * tx / tn + w_align * align[i, 0] + w_together * fx + w_stray * stray[i, 0] * f[i, 2]
        w[1] = w_align * align[i, 1] + w_together * fy + min(max(w_level * (level[i] - y), -.5), .5) + .3 * w_stray * stray[i, 1]
        w[2] = w_round * tz / tn + w_align * align[i, 2] + w_together * fz - w_stray * stray[i, 0] * f[i, 0]
        along = 0.0
        if host[i] >= 0:                                                 # a pilot: to its place by the head
            ux, uy, uz = target[i, 0] - x, target[i, 1] - y, target[i, 2] - z
            d = math.sqrt(ux * ux + uy * uy + uz * uz)
            un = max(d, .8)
            # far from its place it heads for it; within a metre and a half it turns to its host's own way, closing what is left sideways
            # by heading and what is left ahead or behind by pace alone: it does not turn round for a place just behind it
            near = min(max(1.5 - d, 0.0), 1.0)
            on = ux * way[i, 0] + uy * way[i, 1] + uz * way[i, 2]
            w[0] = .25 * w[0] + pull * ((1 - near) * ux / un + near * (way[i, 0] + ux - on * way[i, 0]))
            w[1] = .25 * w[1] + pull * ((1 - near) * uy / un + near * (way[i, 1] + uy - on * way[i, 1]))
            w[2] = .25 * w[2] + pull * ((1 - near) * uz / un + near * (way[i, 2] + uz - on * way[i, 2]))
            along = ux * f[i, 0] + uy * f[i, 1] + uz * f[i, 2]
        press = math.sqrt(avoid[i, 0] ** 2 + avoid[i, 1] ** 2 + avoid[i, 2] ** 2)       # a big animal near: little else matters
        for c in range(3):                                               # but keeping apart from its neighbours always does
            w[c] = w[c] / (1 + press) + avoid[i, c] + w_apart * apart[i, c]
        for c in range(3):                                               # the walls, the sand and the surface: turn along them, the nearer the harder
            below = min(max(1 - (p[i, c] - lo[c]) / room[c], 0.0), 1.5)
            above = min(max(1 - (hi[c] - p[i, c]) / room[c], 0.0), 1.5)
            size = math.sqrt(w[0] * w[0] + w[1] * w[1] + w[2] * w[2])
            if below > 0:
                w[c] = max(w[c], 0.0)
            elif above > 0:
                w[c] = min(w[c], 0.0)
            w[c] += size * (below * below - above * above) * 1.5
        size = max(math.sqrt(w[0] * w[0] + w[1] * w[1] + w[2] * w[2]), 1e-9)
        yaw[i] = math.atan2(w[0], -w[2])
        depth[i] = min(max(y + rise * w[1] / size, y0), y1)
        # pace: catch up with those ahead, wait for those behind, ease off behind one too near; faster when a big animal is close
        ahead = min(max(fx * f[i, 0] + fy * f[i, 1] + fz * f[i, 2] + .5 * (apart[i, 0] * f[i, 0] + apart[i, 1] * f[i, 1] + apart[i, 2] * f[i, 2]), -1.0), 1.0)
        speed[i] = cruise[i] * (1 + .3 * ahead) * (1 + (burst - 1) * min(max(alarm[i], 0.0), 1.0))
        if host[i] >= 0:
            behind = min(apart[i, 0] * f[i, 0] + apart[i, 1] * f[i, 1] + apart[i, 2] * f[i, 2], 0.0)      # another fish close ahead: ease off
            speed[i] = min(max(pace[i] + .8 * along + .3 * behind, .3 * cruise[i], cruise[i] * (1 + (burst - 1) * min(alarm[i], 1.0)) * min(alarm[i] * 4, 1.0)),
                           burst * cruise[i])                           # (it does not idle in its host's way)


@njit(cache=True)
def _stop(p, f, fore, aft, length, L, n_idx, n_at, n_away, n_drift, n_stop, m, dt, held, touched):  # noqa: C901
    """The last resort: see School.limits. L: glass, the walls' x and z, the sand's and the surface's heights. held: (5, fish) was it held
    last time, by glass, walls, sand, surface, outline; touched: how often each began."""
    glass, x0, x1, z0, y0, y1 = L
    n = p.shape[0]
    hit = np.zeros((5, n), np.bool_)
    for i in range(n):
        zmax = -(glass + max(fore[i] * f[i, 2], -aft[i] * f[i, 2]))     # the snout and the tail tip count
        if p[i, 2] > zmax:
            p[i, 2], hit[0, i] = zmax, True
        if p[i, 2] < z0:
            p[i, 2], hit[1, i] = min(p[i, 2] + BACK, z0), True           # (eased back in, never put: the room may have shrunk past it)
        if p[i, 0] < x0:
            p[i, 0], hit[1, i] = min(p[i, 0] + BACK, x0), True
        elif p[i, 0] > x1:
            p[i, 0], hit[1, i] = max(p[i, 0] - BACK, x1), True
        down = y0 + .2 * length[i] + max(-fore[i] * f[i, 1], aft[i] * f[i, 1])
        up = y1 - .2 * length[i] - max(fore[i] * f[i, 1], -aft[i] * f[i, 1])
        if p[i, 1] < down:
            p[i, 1], hit[2, i] = down, True
        elif p[i, 1] > up:
            p[i, 1], hit[3, i] = up, True
    for r in range(m):                                                   # the outlines as last looked at, carried on at their animal's speed
        i, hard = n_idx[r], n_stop[r]
        gx, gy, gz = p[i, 0] - n_at[r, 0] - n_drift[r, 0] * dt, p[i, 1] - n_at[r, 1] - n_drift[r, 1] * dt, p[i, 2] - n_at[r, 2] - n_drift[r, 2] * dt
        d = math.sqrt(gx * gx + gy * gy + gz * gz)
        if d > 1e-3:
            ox, oy, oz = gx / d, gy / d, gz / d
        else:
            ox, oy, oz = n_away[r, 0], n_away[r, 1], n_away[r, 2]
        c = -(f[i, 0] * ox + f[i, 1] * oy + f[i, 2] * oz)
        d -= max(fore[i] * c, -aft[i] * c, 0.0)                          # from the skin to its nearest part
        if d < hard:
            oz = min(oz, 0.0)                                            # never towards the glass
            on = max(math.sqrt(ox * ox + oy * oy + oz * oz), 1e-9)
            p[i, 0], p[i, 1], p[i, 2] = p[i, 0] + ox / on * (hard - d), p[i, 1] + oy / on * (hard - d), p[i, 2] + oz / on * (hard - d)
            hit[4, i] = True
    for k in range(5):
        for i in range(n):
            if hit[k, i] and not held[k, i]:
                touched[k] += 1
            held[k, i] = hit[k, i]


@njit(cache=True)
def _press(p, v, f, fore, aft, length, mass, L, stiff, n_idx, n_at, n_away, n_drift, n_stop, m, age, part, push, per, tail_at, held, touched):  # noqa: C901
    """The last resort for fish that move only by their bodies: the same places as `_stop`, but a springy push in newtons on the end of the fish
    that is there (on its snout or on its tail's tip), never a move. v: each fish's velocity (its first three columns); stiff: the spring, radians
    a second; age: seconds since the outlines were looked at. push: (pieces, 3) newtons, written here: each fish's first piece is its snout,
    piece `tail_at` its tail's tip, `per` pieces a fish. A big animal's skin pushes the water ahead of it against the whole fish, so that push is
    shared between the two ends so as not to tip it; so is `part` (metres a second squared: `_part`'s, from its neighbours). held and touched as `_stop`."""
    glass, x0, x1, z0, y0, y1 = L
    n = p.shape[0]
    hit = np.zeros((5, n), np.bool_)
    k, c = stiff * stiff, 2 * stiff
    head, tail = push[0::per], push[tail_at::per]                        # views: one row a fish
    for i in range(n):
        for q in range(3):
            head[i, q], tail[i, q] = part[i, q] * mass[i] * aft[i] / length[i], part[i, q] * mass[i] * fore[i] / length[i]
        mk, mc = mass[i] * k, mass[i] * c
        nose = fore[i] * f[i, 2] >= -aft[i] * f[i, 2]                    # which end is nearer the glass
        past = p[i, 2] + (fore[i] * f[i, 2] if nose else -aft[i] * f[i, 2]) + glass
        if past > 0:
            push = -max(mk * past + mc * v[i, 2], 0.0)
            if nose:
                head[i, 2] += push
            else:
                tail[i, 2] += push
            hit[0, i] = True
        if p[i, 2] < z0:
            head[i, 2] += max(mk * min(z0 - p[i, 2], .1) - mc * v[i, 2], 0.0)
            hit[1, i] = True
        if p[i, 0] < x0:
            head[i, 0] += max(mk * min(x0 - p[i, 0], .1) - mc * v[i, 0], 0.0)
            hit[1, i] = True
        elif p[i, 0] > x1:
            head[i, 0] -= max(mk * min(p[i, 0] - x1, .1) + mc * v[i, 0], 0.0)
            hit[1, i] = True
        nose = -fore[i] * f[i, 1] >= aft[i] * f[i, 1]                    # which end is lower
        past = y0 + .2 * length[i] - (p[i, 1] + (fore[i] * f[i, 1] if nose else -aft[i] * f[i, 1]))
        if past > 0:
            push = max(mk * past - mc * v[i, 1], 0.0)
            if nose:
                head[i, 1] += push
            else:
                tail[i, 1] += push
            hit[2, i] = True
        past = p[i, 1] + (-aft[i] * f[i, 1] if nose else fore[i] * f[i, 1]) - (y1 - .2 * length[i])
        if past > 0:
            push = -max(mk * past + mc * v[i, 1], 0.0)
            if nose:
                tail[i, 1] += push
            else:
                head[i, 1] += push
            hit[3, i] = True
    for r in range(m):                                                   # the outlines as last looked at, carried on at their animal's speed
        i, hard = n_idx[r], n_stop[r]
        gx, gy, gz = p[i, 0] - n_at[r, 0] - n_drift[r, 0] * age, p[i, 1] - n_at[r, 1] - n_drift[r, 1] * age, p[i, 2] - n_at[r, 2] - n_drift[r, 2] * age
        d = math.sqrt(gx * gx + gy * gy + gz * gz)
        if d > 1e-3:
            ox, oy, oz = gx / d, gy / d, gz / d
        else:
            ox, oy, oz = n_away[r, 0], n_away[r, 1], n_away[r, 2]
        along = -(f[i, 0] * ox + f[i, 1] * oy + f[i, 2] * oz)
        d -= max(fore[i] * along, -aft[i] * along, 0.0)                  # from the skin to its nearest part
        if d < hard:
            oz = min(oz, 0.0)                                            # never towards the glass
            on = max(math.sqrt(ox * ox + oy * oy + oz * oz), 1e-9)
            ox, oy, oz = ox / on, oy / on, oz / on
            closing = (v[i, 0] - n_drift[r, 0]) * ox + (v[i, 1] - n_drift[r, 1]) * oy + (v[i, 2] - n_drift[r, 2]) * oz
            push = max(mass[i] * k * (hard - d) - mass[i] * c * closing, 0.0)
            a, b = push * aft[i] / length[i], push * fore[i] / length[i]
            head[i, 0], head[i, 1], head[i, 2] = head[i, 0] + a * ox, head[i, 1] + a * oy, head[i, 2] + a * oz
            tail[i, 0], tail[i, 1], tail[i, 2] = tail[i, 0] + b * ox, tail[i, 1] + b * oy, tail[i, 2] + b * oz
            hit[4, i] = True
    for q in range(5):
        for i in range(n):
            if hit[q, i] and not held[q, i]:
                touched[q] += 1
            held[q, i] = hit[q, i]


@njit(cache=True)
def _clip(v, lo, hi):
    return lo if v < lo else hi if v > hi else v


@njit(cache=True)
def _advance(dt, want_yaw, want_speed, want_depth, alarm, most, quick, calm, steep, bank, b0, b1, b2, length, pos, yaw, pitch, roll, turn, speed, phase, bend):
    """`advance`, fish by fish, in place."""
    for i in range(yaw.shape[0]):
        err = (want_yaw[i] - yaw[i] + math.pi) % (2 * math.pi) - math.pi
        lim = most * (1 + alarm[i])
        turn[i] += (_clip(quick * err, -lim, lim) - turn[i]) * (dt / .12)
        yaw[i] += turn[i] * dt
        slope = calm + (steep - calm) * _clip(alarm[i], 0.0, 1.0)
        pitch[i] += (_clip(.9 * (want_depth[i] - pos[i, 1]), -slope, slope) - pitch[i]) * (dt / .4)
        roll[i] += (_clip(.18 * turn[i], -bank, bank) - roll[i]) * (dt / .25)
        speed[i] += (want_speed[i] - speed[i]) * (dt / .5)
        phase[i] += (b0[i] + max(speed[i] - b1[i], 0.0) * b2[i]) * dt
        bend[i] += (_clip(1.25 * turn[i] * length[i] / max(speed[i], .1), -1.3, 1.3) - bend[i]) * (dt / .2)
        cp, go = math.cos(pitch[i]), speed[i] * dt
        pos[i, 0] += math.sin(yaw[i]) * cp * go
        pos[i, 1] += math.sin(pitch[i]) * go
        pos[i, 2] -= math.cos(yaw[i]) * cp * go


def advance(s: "School", dt: float) -> None:
    """How a fish's place and heading follow what it wants (s.want_yaw, s.want_speed, s.want_depth) when it is NOT on its own body (Bodies):
    plain turning towards the wanted heading, a nose angle from the wanted depth, the speed eased to the wanted one, and straight ahead
    along the nose. In: the wants. Out: pos, yaw, pitch, roll, turn, speed, phase, bend. (Compiled: `_advance`; the same in numpy, and the
    test that they agree: aquarium/service/tests/school_plain.py.)"""
    row = s.row
    _advance(dt, s.want_yaw, s.want_speed, s.want_depth, s.alarm, float(row["turn"]), float(row["quick"]), s.calm, s.steep, float(row.get("bank", .12)),
             *s.beat, s.len, s.pos, s.yaw, s.pitch, s.roll, s.turn, s.speed, s.phase, s.bend)


@njit(cache=True)
def _steer(dt, vel, fwd, u, length, want_yaw, want_speed, want_depth, alarm, X, most, quick, share, settle, calm, steep, nose, asked, yaw, turn, urgent, speed, climb):
    """What each fish on its own body asks of that body, from its three wishes (Bodies.step): a turning rate, a speed, a slope. asked: the turn it
    is asking just now, eased towards the wish. yaw: where it is going (out)."""
    for i in range(yaw.shape[0]):
        # it steers by where it is going, not by where its nose points: a bend swings the nose at once, and steering by that would bend it back
        if math.hypot(vel[i, 0], vel[i, 2]) > .1:
            yaw[i] = math.atan2(vel[i, 0], -vel[i, 2])
        else:
            yaw[i] = math.atan2(fwd[i, 0], -fwd[i, 2])
        hurry = _clip(alarm[i], 0.0, 1.0)
        lim = most * (share + (1 - share) * hurry) * (1 + alarm[i])
        lim = min(lim, max(u[i], .1) / ((1 - .4 * hurry) * length[i]))   # nor a tighter round than a body swims: a length's radius (startled, 0.6)
        err = (want_yaw[i] - yaw[i] + math.pi) % (2 * math.pi) - math.pi
        asked[i] += (_clip(quick * (.5 + .5 * hurry) * err, -lim, lim) - asked[i]) * min(dt / (settle * (1 - .7 * hurry)), 1.0)
        turn[i], urgent[i], speed[i] = asked[i], hurry, want_speed[i]
        slope = calm + (steep - calm) * hurry
        # a fish already nose-up or nose-down past what it may ask is asked back to level, not further: a startled turn does not stand it on end
        over = max(abs(nose[i]) - slope, 0.0)
        climb[i] = _clip(.9 * (want_depth[i] - X[i, 1]), -slope, slope) * max(1 - over / .25, 0.0)


@njit(cache=True)
def _felt(R, pitch_m, roll_m, yawing, u, beat, pitch, roll, turn, speed, amp, att):
    """Where the water has put each fish, for the rules and the wire (Bodies.step): its heading with the beat's swing evened out is what it
    steers by; att (3, fish) is the frame itself, swing and all: yaw, pitch, bank."""
    for i in range(u.shape[0]):
        pitch[i], roll[i], turn[i], speed[i], amp[i] = pitch_m[i], -roll_m[i], yawing[i], max(u[i], .02), beat[i]
        att[0, i] = math.atan2(-R[i, 0, 2], R[i, 2, 2])
        att[1, i] = math.asin(_clip(-R[i, 1, 2], -1.0, 1.0))
        att[2, i] = math.atan2(-R[i, 1, 0], R[i, 1, 1])


@njit(cache=True)
def _record(pos, yaw, pitch, roll, phase, amp, bend, o_p, o_q, o_phase, o_amp, o_bend):
    """School.write's arithmetic (protocol.unreal_pos and unreal_quat, fish by fish)."""
    for i in range(pos.shape[0]):
        o_p[i, 0], o_p[i, 1], o_p[i, 2] = -pos[i, 2] * 100.0, pos[i, 0] * 100.0, pos[i, 1] * 100.0
        sp, cp = math.sin(pitch[i] / 2), math.cos(pitch[i] / 2)
        sy, cy = math.sin(yaw[i] / 2), math.cos(yaw[i] / 2)
        sr, cr = math.sin(roll[i] / 2), math.cos(roll[i] / 2)
        x, y, z, w = cr * sp * sy - sr * cp * cy, -cr * sp * cy - sr * cp * sy, cr * cp * sy - sr * sp * cy, cr * cp * cy + sr * sp * sy
        if w < 0:
            x, y, z, w = -x, -y, -z, -w
        o_q[i, 0], o_q[i, 1], o_q[i, 2], o_q[i, 3] = np.rint(x * 32767), np.rint(y * 32767), np.rint(z * 32767), np.rint(w * 32767)
        o_phase[i] = int(phase[i] % 1.0 * 65536) & 0xFFFF
        o_amp[i] = np.rint(_clip(amp[i], 0.0, 1.0) * 255)
        o_bend[i] = np.rint(_clip(bend[i] / 1.3, -1.0, 1.0) * 127)


class Bodies:
    """The school's fish as bodies that move only by what they do (aquarium/service/world/swim.py; the trevally's pieces and reflexes:
    aquarium/tools/bigtank_jack_swim.py). In: the school's three wishes a fish. Each becomes what a fish can do about it: a turning rate, a
    speed to beat for, a slope to hold (`_steer`). Where the fish then is, is the water's answer (`_felt`). The glass, the walls, the sand, the
    surface and a big animal's skin are springs on a fish's snout or tail tip (`_press`), felt only if its steering failed, and counted like
    the old last resort. Every loop is compiled and made ready here, before the first step; the same in numpy:
    aquarium/service/tests/school_plain.py.

    The pieces' travel is the mesh's own: the row's `drawn_swing` (1: the travel first drawn; bigtank_jack_swim.DRAWN_SWING: the mesh as
    bigtank_jack draws it now), and the record's amp is the beat itself, 1 while it beats."""

    STIFF = 10.0                                                         # radians a second: how hard a wall is to a fish
    CALM = .4                                                            # the share of its full turning rate (the row's `turn`) an unhurried fish asks at most
    SETTLE = .2                                                          # seconds: a wish to turn becomes a turn this late (a calm fish does not twitch)

    def __init__(self, s: "School"):
        from aquarium.service.world import swim as W
        from aquarium.tools import bigtank_jack_swim as JS
        from aquarium.tools.bigtank_behave import turn
        n, per = s.n, JS.per()
        self.p = W.Pieces(np.repeat(np.arange(n), per))
        self.spine = JS.body(self.p, slice(0, n * per), n, s.len, swing=float(s.row.get("drawn_swing", 1.0)) / JS.DRAWN_SWING)
        self.spine.phase[:] = s.phase
        self.spine.shape()
        self.swim = W.Swim(self.p, s.pos, np.stack([turn(y, 0.0, 0.0) for y in s.yaw]), righting=self.spine.mass * W.G * JS.METACENTRE * s.len)
        self.swim.start(s.fwd() * s.speed[:, None])
        self.motor = JS.Motor(self.spine, s.beat[0] + np.maximum(s.cruise - s.beat[1], 0) * s.beat[2], s.cruise)
        self.who, self.per, self.tail_at = np.arange(n), per, len(JS.STATIONS) - 1
        self.push, self.part = np.zeros((n * per, 3)), np.zeros((n, 3))
        self.looked = 0.0                                                # when the outlines were last looked at
        self.turn = np.zeros(n)                                          # the turning it is asking of its body just now
        s.pos = self.swim.X                                              # one array: the rules read where the water has put each fish
        s.phase, s.bend = self.spine.phase, self.spine.bend              # and what its spine is doing, for the wire
        s.amp, s.att = np.ones(n), np.zeros((3, n))
        self._warm(s, W, JS)

    def _warm(self, s: "School", W, JS) -> None:
        """Compile (or load from disk) every loop a step uses, now: on one fish apart and on copies, so nothing here moves."""
        p, sp, w, m = JS.alone()
        who = np.arange(1)
        m.sense(w, who, 1 / 60)
        m.act(1 / 60)
        w.step(1 / 60, push=np.zeros((len(p.owner), 3)))
        m, sw, c, n = self.motor, self.swim, (lambda x: x.copy()), s.n
        m.sense(sw, self.who, 0.0)                                       # (no time passes: it only reads what the bodies are doing)
        z = np.zeros(n)
        _steer(1 / 60, m.vel, m.fwd, m.u, s.len, s.want_yaw, s.want_speed, s.want_depth, s.alarm, sw.X, float(s.row["turn"]), float(s.row["quick"]), self.CALM, self.SETTLE,
               s.calm, s.steep, m.pitch, c(z), c(z), c(z), c(z), c(z), c(z))
        _press(sw.X, sw.xi, m.fwd, s.fore, s.aft, s.len, self.spine.mass, s._L, self.STIFF, *s._near, 0, 0.0, np.zeros((n, 3)), c(self.push), self.per, self.tail_at,
               np.zeros((5, n), bool), np.zeros(5, np.int64))
        _felt(sw.R, m.pitch, m.roll, m.yawing, m.u, self.spine.amp, c(z), c(z), c(z), c(z), c(z), np.zeros((3, n)))

    def step(self, s: "School", dt: float) -> None:
        m, sw, row = self.motor, self.swim, s.row
        m.sense(sw, self.who, dt)
        _steer(dt, m.vel, m.fwd, m.u, s.len, s.want_yaw, s.want_speed, s.want_depth, s.alarm, sw.X, float(row["turn"]), float(row["quick"]), self.CALM, self.SETTLE,
               s.calm, s.steep, m.pitch, self.turn, s.yaw, m.turn, m.urgent, m.speed, m.climb)
        m.act(dt)
        _part(sw.X, sw.xi, m.fwd, s.fore, s.aft, s.wide_m, s.deep_m, s._o[6], *SQUEEZE, self.part)
        _press(sw.X, sw.xi, m.fwd, s.fore, s.aft, s.len, self.spine.mass, s._L, self.STIFF, *s._near, s._m, s.t - self.looked, self.part, self.push, self.per,
               self.tail_at, s._held, s._touched)
        sw.step(dt, push=self.push)
        _felt(sw.R, m.pitch, m.roll, m.yawing, m.u, self.spine.amp, s.pitch, s.roll, s.turn, s.speed, s.amp, s.att)


class School:
    def __init__(self, row: dict, tank: dict, seed: int, names: list[str] = (), body: bool = False, others=()):
        """names: the big animals' species, in the order `step` is given them (for the berth each is owed). body: the fish move only by their
        own bodies (Bodies); else by `advance`. others: places (N, 3) already taken in the tank when it begins (big animals, other schools)."""
        self.row, self.n = row, row["count"]
        n, rng = self.n, np.random.default_rng([seed, 4, row["id"]])
        self.rng = rng
        self.variant, self.len = members(row, seed)
        self.beat = tuple(np.ascontiguousarray(np.broadcast_to(b, (n,)), float) for b in beat(self.len, row))
        self.calm, self.steep = float(min(row.get("pitch_calm", .26), row["pitch"])), float(row["pitch"])       # the slope it will take, unhurried and startled
        self.look, self.others = 1, []                                  # which step of THINK it looks on, and the other schools it keeps clear of (`meet`)
        self.fore, self.aft = pivot() * self.len, (1 - pivot()) * self.len       # from its origin to the snout and to the tail's tip
        thick = row.get("body", (.12, .25))                             # its width and its depth as shares of its length (the trevally's: mesh and trace)
        self.wide_m, self.deep_m = thick[0] * self.len, thick[1] * self.len
        self.floor, self.surface = tank["floor"], tank["surface"]
        self.w, self.w_skin = row["weights"], float(row["weights"].get("skin", 1.0))       # `skin`: how hard it steers off a body it is about to touch
        self.k = min(row["neighbours"], n - 1)
        self.apart, self.reach, self.see2 = row["apart"] * self.len, row["reach"], row["see"] ** 2
        self.cruise = rng.uniform(*row["speed"], n)                     # each one's own easy pace, for life
        self.hard, self.lead = float(row["berth"]["touch"]), float(row["berth"]["lead_s"])       # `lead_s`: it also keeps clear of where a big animal will be then
        self.stop = float(row["berth"]["stop"])                         # `touch`: where the push away is full; `stop`: where the last resort acts
        self.berth = np.array([row["berth"].get(k, row["berth"]["other"]) for k in names])
        self.fear = np.array([row["fear"].get(k, row["fear"]["other"]) for k in names])
        # its walls are the room's (`room`: the world may change it while it runs), less its own margins: the row's `walls` gives where it turns back in
        # a tank of ROOM's size, and what counts is how far in that is from each wall
        wl, ww, pl = row["walls"], row["weights"], row.get("pilot") or {}
        r = tank.get("room") or ROOM                               # the scene file names its walls ({"x": [left, right], "z": back})
        self.room = (*r["x"], r["z"]) if isinstance(r, dict) else tuple(r)
        self.inset = (wl["x"][0] - ROOM[0], ROOM[1] - wl["x"][1], wl["z"][0] - ROOM[2])
        self._K = np.array([0, 0, 1, 1, row["sense"], ww["round"], ww["align"], ww["together"], ww["apart"], ww["stray"], ww["level"], row["loose_m"],
                            wl["turn_m"], 0, 0, 0, wl["z"][1], self.floor + wl["sand"], self.surface - wl["top"], row["rise_m"],
                            row["burst"], pl.get("pull", 0.0), *row["level"], *row["ring_scale"], row["tau_s"]], float)
        self._L = np.array([wl["glass"], 0, 0, 0, self.floor + .05, self.surface - .05], float)
        self._walls()
        cx, cz, a, b = self._K[:4]
        # they begin together, somewhere on their way round: of a dozen places, the one with the most room from who is there already
        taken = np.asarray(others, float).reshape(-1, 3)
        start = lambda q: np.array([cx + .8 * a * np.cos(q), np.mean(row["level"]), cz + .8 * b * np.sin(q)])        # noqa: E731
        q = max(rng.uniform(0, 2 * np.pi, 12), key=lambda q: np.linalg.norm(taken - start(q), axis=1).min() if len(taken) else 0.0)
        edge = row["walls"]["turn_m"]                                    # in the water it keeps to: not against the glass
        lo, hi = np.array([self._K[13] + edge, self.floor + .6, self._K[15] + edge]), np.array([self._K[14] - edge, self.surface - .5, self._K[16] - edge])
        self.pos = np.zeros((n, 3))
        for i in range(n):                                               # and no fish on top of another: a few deals each, the roomiest kept
            deal = np.clip(start(q) + rng.normal(0, 1, (12, 3)) * (1.6, .45, 1.6), lo, hi)
            self.pos[i] = deal[np.argmax(np.minimum(np.linalg.norm(deal[:, None] - self.pos[None, :i], axis=-1).min(1), 1.0 * self.len[i]))] if i else deal[0]
        self.yaw = np.arctan2(-row["sense"] * a * np.sin(q), -row["sense"] * b * np.cos(q)) + rng.normal(0, .2, n)
        self.pitch, self.roll, self.turn, self.bend = (np.zeros(n) for _ in range(4))
        self.speed, self.phase = self.cruise.copy(), rng.uniform(0, 1, n)
        self.level = rng.uniform(*row["level"], n)                      # the height it likes just now
        self.wide = rng.uniform(*row["ring_scale"], n)                  # and how wide a round
        self.stray = np.zeros((n, 2))                                    # its own small wanderings of heading and height
        self.want_yaw, self.want_depth, self.want_speed = self.yaw.copy(), self.pos[:, 1].copy(), self.cruise.copy()
        self.avoid, self.alarm = np.zeros((n, 3)), np.zeros(n)
        self.host = np.full(n, -1)                                       # the big animal a pilot is keeping station by
        p = row.get("pilot")
        self.pilot = (self.variant == p["variant"]) if p else np.zeros(n, bool)
        self.until = rng.uniform(0, p["stay_s"][1], n) if p else np.zeros(n)
        self.side = rng.uniform(-1, 1, (n, 2))                           # where by the head, each its own
        self.target, self.pace = self.pos.copy(), self.cruise.copy()     # a pilot's place by its host, and the host's speed
        self.way = np.zeros((n, 3))                                      # ... and the way the host is heading
        self.t = 0.0
        self._touched, self._held = np.zeros(5, np.int64), np.zeros((5, n), bool)        # times the last resort began to hold a fish
        self._o = [np.zeros((n, 3)) for _ in range(4)] + [np.zeros(n, np.int64), np.zeros(n, np.int64), np.full((n, self.k), -1, np.int64)]
        most = n * max(len(names), 1)                                    # for `limits`: each fish near a big animal at the last look
        self._near, self._m = _noted(most), 0
        self._least = np.full((max(len(names), 1), 1), 9.0)             # each big animal's nearest fish at the last look, skin to fish
        # the wire's amp is a share of the mesh's drawn tail travel. Moved along its path a fish shows the measured sweep at every speed (the beat's
        # rate is what changes): 1 on the travel first drawn, less on a mesh drawn wider (the row's `drawn_swing`). On its own body: Bodies
        self.amp, self.att = np.full(n, 1.0 / float(row.get("drawn_swing", 1.0))), None
        self._cover = {}                                                 # big animal -> how far its skin is from the nearest of its rough points
        self._spare, self._apart = np.full(1, 9.0), np.zeros((n, 3))
        self._seen = (-1.0,)
        self._points = min(5, max(2, int(np.ceil(self.len.max() / .14)) + 1))    # places along a body that another school's fish keep clear of
        self._warm()
        self.body = Bodies(self) if body else None

    def _walls(self) -> None:
        """Where the water ends, from `room` as it is now: called every step. Its way round the tank (the row's `ring`) widens and narrows with it."""
        x0, x1, back = self.room
        K, (cx, cz, a, b) = self._K, self.row["ring"]
        sx, sz = (x1 - x0) / (ROOM[1] - ROOM[0]), back / ROOM[2]
        K[0], K[1], K[2], K[3] = .5 * (x0 + x1) + (cx - .5 * (ROOM[0] + ROOM[1])) * sx, cz * sz, a * sx, b * sz
        K[13], K[14], K[15] = x0 + self.inset[0], x1 - self.inset[1], back + self.inset[2]
        self._L[1], self._L[2], self._L[3] = K[13] - .3, K[14] + .3, K[15] - .3

    def _warm(self) -> None:
        """Compile (or load from disk) the loops now, not at the first look: on copies, so nothing moves."""
        c = lambda x: x.copy()
        n, f, z3, z = self.n, self.fwd(), np.zeros((self.n, 3)), np.zeros(self.n)
        _flock(self.pos, f, self.speed, self.fore, self.aft, self.wide_m, self.deep_m, self.apart, self.w_skin, float(self.reach), float(self.see2), self.k, *[c(o) for o in self._o])
        _berth(self.pos, f, self.fore, self.aft, self.pos, self.pos, 0.0, np.zeros(3), np.zeros(3), 0.0, self.host, 0, 1.0, self.hard, 1.0, 0.0, self.lead, self.stop, c(z3), np.zeros(n),
               *[c(o) for o in self._near], 0, np.ones(1))
        _wish(self.pos, f, z3, z3, z3, z3, np.zeros(n, np.int64), np.zeros(n, np.int64), z3, np.zeros(n), c(self.level), c(self.wide), c(self.stray),
              np.zeros((n, 4)), self.host, self.target, self.pace, self.way, self.cruise, self._K, .05, c(z), c(z), c(z))
        _stop(c(self.pos), f, self.fore, self.aft, self.len, self._L, *self._near, 0, 1 / 60, np.zeros((5, n), bool), np.zeros(5, np.int64))
        _advance(1 / 60, self.want_yaw, self.want_speed, self.want_depth, self.alarm, float(self.row["turn"]), float(self.row["quick"]), self.calm, self.steep,
                 float(self.row.get("bank", .12)), *self.beat, self.len, c(self.pos), c(z), c(z), c(z), c(z), c(self.speed), c(z), c(z))
        _record(self.pos, z, z, z, z, z, z, *(np.zeros(n, P.REC)[f] for f in ("p", "q", "phase", "amp", "bend")))
        _part(self.pos, np.zeros((n, 6)), f, self.fore, self.aft, self.wide_m, self.deep_m, self._o[6], PART, .6, c(z3))

    @property
    def touched(self) -> dict:
        return dict(zip(("glass", "walls", "sand", "surface", "outline"), (int(v) for v in self._touched)))

    # ------------------------------------------------------------------------------------------------ what it is

    def slope(self) -> np.ndarray:
        """The steepest it will go up or down just now: a shallow slope unhurried (the row's `pitch_calm`, 15 degrees if it has none), up to
        the row's `pitch` with a big animal on it."""
        return self.calm + (self.steep - self.calm) * np.clip(self.alarm, 0, 1)

    def fwd(self) -> np.ndarray:
        cp = np.cos(self.pitch)
        return np.stack([np.sin(self.yaw) * cp, np.sin(self.pitch), -np.cos(self.yaw) * cp], 1)

    def ends(self) -> tuple[np.ndarray, np.ndarray]:
        """Snouts and tail tips."""
        f = self.fwd()
        return self.pos + f * self.fore[:, None], self.pos - f * self.aft[:, None]

    def along(self, k: int = 5) -> np.ndarray:
        """(fish, k, 3): k places along each body's middle line, snout to tail tip (straight: the bend is not in it)."""
        at = self.fore[:, None] - np.linspace(0, 1, k)[None, :] * self.len[:, None]
        return self.pos[:, None, :] + at[..., None] * self.fwd()[:, None, :]

    def axes(self, i: int) -> np.ndarray:
        """One fish's body axes as columns (right, up, tail), as bigtank_behave.turn gives them."""
        from aquarium.tools.bigtank_behave import turn
        return turn(self.yaw[i], self.pitch[i], self.roll[i])

    # ------------------------------------------------------------------------------------------------ what each fish wants

    def wants(self, animals: list, dt: float) -> None:
        """Every rule a fish has, as three wishes: want_yaw (heading), want_speed (m/s), want_depth (the height it would be at). dt: since
        the last look. Nothing here moves a fish or knows how one moves."""
        self._animals(animals, dt)
        p, f = self.pos, self.fwd()
        apart, align, among, far, seen, known, near = self._o
        _flock(p, f, self.speed, self.fore, self.aft, self.wide_m, self.deep_m, self.apart, self.w_skin, float(self.reach), float(self.see2), self.k, apart, align, among, far, seen, known, near)
        _wish(p, f, apart, align, among, far, seen, known, self.avoid, self.alarm, self.level, self.wide, self.stray, self.rng.normal(0, 1, (self.n, 4)),
              self.host, self.target, self.pace, self.way, self.cruise, self._K, dt, self.want_yaw, self.want_depth, self.want_speed)

    def _animals(self, animals: list, dt: float) -> None:
        """Part of `wants`: the berth from each big animal's true outline and from where it will be (`avoid`, `alarm`); the pilots choose,
        keep and leave their hosts (`target`, `pace`, `way`); and the berth from the other schools' fish (`_others`)."""
        p, row = self.pos, self.row
        self.avoid[:] = 0.0
        self.alarm *= np.exp(-dt / .8)
        self._m = 0
        f = self.fwd() * self.speed[:, None]
        if animals:
            self._big(animals, f, dt)
        for k, (o, berth, fear) in enumerate(self.others):
            H, rough, cover, mid, drift, wide = o.seen()
            reach = wide + berth + 1.0 + (float(np.linalg.norm(drift)) + row["speed"][1]) * self.lead
            gap = p - mid
            if np.einsum("ij,ij->i", gap, gap).min() < reach * reach:
                self._m = _berth(p, f, self.fore, self.aft, H, rough, cover, mid, drift, reach * reach, self.host, -2 - k, berth, self.hard, float(self.w["berth"]), fear, self.lead,
                                 .5 * float(self.wide_m.max() + o.wide_m.max()) + .02,       # skin to skin, a finger's width
                                 self.avoid, self.alarm, *self._near, self._m, self._spare)

    def seen(self) -> tuple:
        """This school as another school's fish see it, worked out once a step however many ask: its fish as places along their bodies
        (fish * a few, 3), its middle, the way it is moving as a whole, and how far its fish reach from the middle. The other school treats that as
        it treats a big animal's outline: the nearest place now and the nearest as they will stand soon (`_berth`). At these numbers (a few hundred
        places) the plain compiled search costs less than building a tree would."""
        if self._seen[0] != self.t:
            f = self.fwd()
            at = self.fore[:, None] - np.linspace(0, 1, self._points)[None, :] * self.len[:, None]
            mid = self.pos.mean(0)
            gap = self.pos - mid
            H = np.ascontiguousarray((self.pos[:, None, :] + at[..., None] * f[:, None, :]).reshape(-1, 3))
            self._seen = (self.t, H, np.ascontiguousarray(self.pos), float(max(self.fore.max(), self.aft.max())), mid,
                          (f * self.speed[:, None]).mean(0), float(np.sqrt(np.einsum("ij,ij->i", gap, gap).max())) + float(self.len.max()))
        return self._seen[1:]

    def _big(self, animals: list, f: np.ndarray, dt: float) -> None:
        """Part of `_animals`: the big animals and the pilots. f: every fish's velocity."""
        p, row = self.pos, self.row
        pil = row.get("pilot")
        at = np.array([a.pos for a in animals])
        if pil:
            self.until -= dt
            due = np.nonzero(self.pilot & (self.until <= 0))[0]
            if due.size:                                                 # a handful of fish, and only when one changes its mind
                for i in due:
                    if self.host[i] >= 0:
                        self.host[i], self.until[i] = -1, self.rng.uniform(*pil["stay_s"]) * (1 - pil["weight"]) / max(pil["weight"], 1e-3)
                    else:
                        d = np.linalg.norm(at - p[i], axis=1)
                        j = int(np.argmin(d))
                        ok = d[j] < pil["reach"] and animals[j].do == animals[j].idle
                        self.host[i], self.until[i] = (j, self.rng.uniform(*pil["stay_s"])) if ok else (-1, 5.0)
        gap = p[None, :, :] - at[:, None, :]
        nearest = np.einsum("ajk,ajk->aj", gap, gap).min(1)             # each animal's nearest fish, middle to middle, squared
        hosts = set(self.host[self.pilot].tolist())
        for j, a in enumerate(animals):
            if j in hosts:
                mine = self.host == j
                if a.do != a.idle:                                       # it is off to do something no small fish keeps up with
                    self.until[mine] = 0.0
                ahead, up, right = -a.A[:, 2], a.A[:, 1], a.A[:, 0]
                self.target[mine] = (a.pos + ahead * (.5 * a.bl + pil["ahead"]) + right * (self.side[mine, :1] * pil["beside"])
                                     - up * (pil["below"] * self.side[mine, 1:]))
                self.pace[mine], self.way[mine] = a.speed, ahead
            reach = .7 * a.span + self.berth[j] + 1.0 + (a.speed + row["speed"][1]) * self.lead
            if nearest[j] >= reach * reach:
                continue
            self._least[j, 0] = 9.0
            H = np.ascontiguousarray(self.skin(j), float)
            rough = np.ascontiguousarray(H[::ROUGH])
            if j not in self._cover:                                     # its shape changes a little as it swims: a quarter more than it is now
                self._cover[j] = 1.25 * max(float(np.sqrt(((H[k::ROUGH, None] - rough[None]) ** 2).sum(-1).min(1).max())) for k in range(ROUGH) if len(H[k::ROUGH]))
            self._m = _berth(p, f, self.fore, self.aft, H, rough, self._cover[j], a.pos, -a.A[:, 2] * a.speed, reach * reach, self.host, j, float(self.berth[j]), self.hard,
                             float(self.w["berth"]), float(self.fear[j]), self.lead, self.stop, self.avoid, self.alarm, *self._near, self._m, self._least[j])

    # ------------------------------------------------------------------------------------------------ the last resort

    def limits(self, dt: float) -> None:
        """What steering did not prevent: a fish is stopped at the glass, the walls, the sand, the surface and a big animal's skin. Each time
        this begins to hold a fish is counted in `touched`."""
        _stop(self.pos, self.fwd(), self.fore, self.aft, self.len, self._L, *self._near, self._m, dt, self._held, self._touched)

    def step(self, dt: float, animals: list = (), tick: int = 0, skin=None) -> None:
        """skin(j): places on big animal j's skin where they are now (World._skin, which keeps each one's shape); without it each is asked."""
        self.t += dt
        self.skin = skin or (lambda j: animals[j].hull()[:, :3])
        self._walls()
        look = tick % THINK == self.look
        if look:
            self.wants(animals, THINK * dt)
        if self.body is not None:
            if look:
                self.body.looked = self.t
            self.body.step(self, dt)
            return
        advance(self, dt)
        f = self.fwd()
        _part(self.pos, f * self.speed[:, None], f, self.fore, self.aft, self.wide_m, self.deep_m, self._o[6], PART, .6, self._apart)
        self.pos += self._apart * dt
        if tick % THINK == (self.look + 1) % THINK:                      # a fish moves 6 cm at most between these
            self.limits(dt)

    # ------------------------------------------------------------------------------------------------ the wire

    def write(self, rec: np.ndarray, teleported: np.ndarray) -> None:
        """Its fish into their rows of the state message (protocol.REC). The record is the sharks': phase the tail beat in turns; amp the
        tail's travel as a share of what its mesh draws (moved along its path: 1 / the row's `drawn_swing`, the measured sweep at every speed; on
        its own body: the spine's own beat, 1 = the full drawn swing, 0 = a glide); bend the spine's turn from snout
        to tail tip, 1 = 1.3 rad to the right. On its own body the attitude is the frame's own, the beat's swing in it. (Compiled: `_record`.)"""
        yaw, pitch, roll = (self.yaw, self.pitch, self.roll) if self.att is None else self.att
        _record(self.pos, yaw, pitch, roll, self.phase, self.amp, self.bend, rec["p"], rec["q"], rec["phase"], rec["amp"], rec["bend"])
        rec["flags"] = np.where(teleported, P.TELEPORT, 0)

    def report(self) -> dict:
        mid = self.pos.mean(0)
        per = 60.0 / max(self.t * self.n, 1e-9)
        return {"fish": self.n, "spread_m": round(float(np.linalg.norm(self.pos - mid, axis=1).mean()), 2), "with a host": int((self.host >= 0).sum()),
                "stopped per fish-minute": {k: round(v * per, 3) for k, v in self.touched.items()}}


if __name__ == "__main__":                                              # compile the loops and keep them on disk
    import json
    import sys
    import time
    t = time.time()
    scene = json.loads(open(sys.argv[1]).read())
    rows = [r for r in scene["species"] if r["make"] == "school"]
    for r in rows:
        for body in (False, True):
            School(r, {"floor": -1.6, **scene["tank"]}, 0, ["manta"], body=body)
    print(f"the school's compiled loops are ready ({time.time() - t:.1f} s)" if rows else "no school in that scene file")
