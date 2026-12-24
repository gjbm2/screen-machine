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

THINK = 3                # steps between a fish's looks about it: 20 times a second
FRESH_S = 0.3            # a big animal's outline is asked for again no sooner than this, and one animal at a look (a manta's or the turtle's
                         # costs 2 to 3 ms); between, it is carried with the animal as it was (its flapping parts are then that much out of date)
CLOSE_S = 0.1            # ... and this soon while a fish is within half a metre of touching it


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


def pivot() -> float:
    """Where a fish's own origin lies along it, from the snout (what it turns about: the trevally's mesh says)."""
    try:
        from aquarium.tools.bigtank_jack import PIVOT
        return float(PIVOT)
    except ImportError:
        return 0.5


@njit(cache=True)
def _flock(p, f, apart, reach, see2, k, o_apart, o_align, o_among, o_far, o_seen, o_known):
    """For each fish, from its k nearest: the push apart (the nearer the much harder), the way they point and the way to their middle (those
    within `reach`, and how many those are); and the sum of the places of all it can see (within sqrt(see2)) with their number."""
    n = p.shape[0]
    bd, bj = np.empty(k), np.empty(k, np.int64)
    for i in range(n):
        for c in range(k):
            bd[c], bj[c] = 1e18, -1
        sx = sy = sz = 0.0
        seen = 0
        for j in range(n):
            if j == i:
                continue
            dx, dy, dz = p[i, 0] - p[j, 0], p[i, 1] - p[j, 1], p[i, 2] - p[j, 2]
            d2 = dx * dx + dy * dy + dz * dz
            if d2 < see2:
                sx, sy, sz, seen = sx + p[j, 0], sy + p[j, 1], sz + p[j, 2], seen + 1
            if d2 < bd[k - 1]:
                c = k - 1
                while c > 0 and bd[c - 1] > d2:
                    bd[c], bj[c] = bd[c - 1], bj[c - 1]
                    c -= 1
                bd[c], bj[c] = d2, j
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
def _berth(p, vel, fore, aft, H, apos, avel, reach2, host, j, berth, hard, weight, fear, lead, avoid, alarm, n_idx, n_at, n_away, n_drift, m, least):
    """One big animal (its outline H, where it is and how it moves) against every fish within reach: the push away from the nearest point
    of its outline now, and from the nearest as they will stand to each other `lead` seconds on, and outward from the line it travels along (a fish
    over a manta's wing goes out past the tip, not only up); a shark frightens, and any skin within about a metre makes a fish quicken. A pilot keeps only a
    little clear of its own host. Distances are from the skin to the nearest part of the fish: its snout or its tail tip if that points there. Each fish in reach is noted for `_stop` (which, its nearest point, the way out, the animal's drift), from
    place m on; returns the new count. least[0]: the least distance found, skin to fish."""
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
        now, at = _nearest(p[i], H, 1)
        for c in range(3):
            q2[c] = p[i, c] + (vel[i, c] - avel[c]) * lead
        soon, at2 = _nearest(q2, H, 2)
        mine = host[i] == j
        b = hard + .5 if mine else berth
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
        alarm[i] = max(alarm[i], min(max((max(s0, s1) - .4) / .4, 0.0), 1.0))       # any skin that near, its own host's too: it quickens to get clear
        n_idx[m] = i
        m += 1
    return m


@njit(cache=True)
def _wish(p, f, apart, align, among, far, seen, known, avoid, alarm, level, wide, stray, noise, host, target, pace, cruise, K, dt, yaw, depth, speed):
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
            un = max(math.sqrt(ux * ux + uy * uy + uz * uz), .8)
            w[0], w[1], w[2] = .25 * w[0] + pull * ux / un, .25 * w[1] + pull * uy / un, .25 * w[2] + pull * uz / un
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
def _stop(p, f, fore, aft, length, L, hard, n_idx, n_at, n_away, n_drift, m, dt, held, touched):  # noqa: C901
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
            p[i, 2], hit[1, i] = z0, True
        if p[i, 0] < x0:
            p[i, 0], hit[1, i] = x0, True
        elif p[i, 0] > x1:
            p[i, 0], hit[1, i] = x1, True
        down = y0 + .2 * length[i] + max(-fore[i] * f[i, 1], aft[i] * f[i, 1])
        up = y1 - .2 * length[i] - max(fore[i] * f[i, 1], -aft[i] * f[i, 1])
        if p[i, 1] < down:
            p[i, 1], hit[2, i] = down, True
        elif p[i, 1] > up:
            p[i, 1], hit[3, i] = up, True
    for r in range(m):                                                   # the outlines as last looked at, carried on at their animal's speed
        i = n_idx[r]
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
def _press(p, v, f, fore, aft, length, mass, L, hard, stiff, n_idx, n_at, n_away, n_drift, m, age, head, tail, held, touched):  # noqa: C901
    """The last resort for fish that move only by their bodies: the same places as `_stop`, but a springy push in newtons on the end of the fish
    that is there (head: on its snout; tail: on its tail's tip), never a move. v: each fish's velocity; stiff: the spring, radians a second;
    age: seconds since the outlines were looked at. held and touched as `_stop`."""
    glass, x0, x1, z0, y0, y1 = L
    n = p.shape[0]
    hit = np.zeros((5, n), np.bool_)
    k, c = stiff * stiff, 2 * stiff
    for i in range(n):
        for q in range(3):
            head[i, q], tail[i, q] = 0.0, 0.0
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
            head[i, 2] += max(mk * (z0 - p[i, 2]) - mc * v[i, 2], 0.0)
            hit[1, i] = True
        if p[i, 0] < x0:
            head[i, 0] += max(mk * (x0 - p[i, 0]) - mc * v[i, 0], 0.0)
            hit[1, i] = True
        elif p[i, 0] > x1:
            head[i, 0] -= max(mk * (p[i, 0] - x1) + mc * v[i, 0], 0.0)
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
        i = n_idx[r]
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
            if fore[i] * along >= -aft[i] * along:
                head[i, 0], head[i, 1], head[i, 2] = head[i, 0] + push * ox, head[i, 1] + push * oy, head[i, 2] + push * oz
            else:
                tail[i, 0], tail[i, 1], tail[i, 2] = tail[i, 0] + push * ox, tail[i, 1] + push * oy, tail[i, 2] + push * oz
            hit[4, i] = True
    for q in range(5):
        for i in range(n):
            if hit[q, i] and not held[q, i]:
                touched[q] += 1
            held[q, i] = hit[q, i]


def advance(s: "School", dt: float) -> None:
    """How a fish's place and heading follow what it wants (s.want_yaw, s.want_speed, s.want_depth) when it is NOT on its own body (Bodies):
    plain turning towards the wanted heading, a nose angle from the wanted depth, the speed eased to the wanted one, and straight ahead
    along the nose. In: the wants. Out: pos, yaw, pitch, roll, turn, speed, phase, bend."""
    row = s.row
    err = (s.want_yaw - s.yaw + np.pi) % (2 * np.pi) - np.pi
    most = row["turn"] * (1 + s.alarm)
    s.turn += (np.clip(row["quick"] * err, -most, most) - s.turn) * (dt / .12)
    s.yaw += s.turn * dt
    steep = s.slope()
    s.pitch += (np.clip(.9 * (s.want_depth - s.pos[:, 1]), -steep, steep) - s.pitch) * (dt / .4)
    bank = row.get("bank", .12)                                          # a fish weighs nothing in water: it hardly leans into a turn
    s.roll += (np.clip(.18 * s.turn, -bank, bank) - s.roll) * (dt / .25)
    s.speed += (s.want_speed - s.speed) * (dt / .5)
    s.phase += (s.beat[0] + np.maximum(s.speed - s.beat[1], 0) * s.beat[2]) * dt
    s.bend += (np.clip(1.25 * s.turn * s.len / np.maximum(s.speed, .1), -1.3, 1.3) - s.bend) * (dt / .2)
    s.pos += s.fwd() * (s.speed * dt)[:, None]


class Bodies:
    """The school's fish as bodies that move only by what they do (aquarium/service/world/swim.py; the trevally's pieces and reflexes:
    aquarium/tools/bigtank_jack_swim.py). In: the school's three wishes a fish. Each becomes what a fish can do about it: a turning rate, a
    speed to beat for, a slope to hold. Where the fish then is, is the water's answer. The glass, the walls, the sand, the surface and a big
    animal's skin are springs on a fish's snout or tail tip (`_press`), felt only if its steering failed, and counted like the old last resort."""

    STIFF = 10.0                                                         # radians a second: how hard a wall is to a fish
    CALM = .4                                                            # the share of its full turning rate (the row's `turn`) an unhurried fish asks at most
    SETTLE = .2                                                          # seconds: a wish to turn becomes a turn this late (a calm fish does not twitch)

    def __init__(self, s: "School"):
        from aquarium.service.world import swim as W
        from aquarium.tools import bigtank_jack_swim as JS
        from aquarium.tools.bigtank_behave import turn
        n, per = s.n, JS.per()
        self.p = W.Pieces(np.repeat(np.arange(n), per))
        self.spine = JS.body(self.p, slice(0, n * per), n, s.len)
        self.spine.phase[:] = s.phase
        self.spine.shape()
        self.swim = W.Swim(self.p, s.pos, np.stack([turn(y, 0.0, 0.0) for y in s.yaw]), righting=self.spine.mass * W.G * JS.METACENTRE * s.len)
        self.swim.start(s.fwd() * s.speed[:, None])
        self.motor = JS.Motor(self.spine, s.beat[0] + np.maximum(s.cruise - s.beat[1], 0) * s.beat[2], s.cruise)
        self.who, self.swing = np.arange(n), JS.SWING
        self.head, self.tail = np.arange(n) * per, np.arange(n) * per + len(JS.STATIONS) - 1
        self.push, self.f_head, self.f_tail = np.zeros((n * per, 3)), np.zeros((n, 3)), np.zeros((n, 3))
        self.looked = 0.0                                                # when the outlines were last looked at
        self.turn = np.zeros(n)                                          # the turning it is asking of its body just now
        s.pos = self.swim.X                                              # one array: the rules read where the water has put each fish

    def step(self, s: "School", dt: float) -> None:
        m, sw, row = self.motor, self.swim, s.row
        m.sense(sw, self.who, dt)
        fwd = m.fwd
        # it steers by where it is going, not by where its nose points: a bend swings the nose at once, and steering by that would bend it back
        going = np.where((np.hypot(m.vel[:, 0], m.vel[:, 2]) > .1)[:, None], m.vel, fwd)
        yaw = np.arctan2(going[:, 0], -going[:, 2])
        urgent = np.clip(s.alarm, 0, 1)
        most = row["turn"] * (self.CALM + (1 - self.CALM) * urgent) * (1 + s.alarm)
        wish = np.clip(row["quick"] * (.5 + .5 * urgent) * ((s.want_yaw - yaw + np.pi) % (2 * np.pi) - np.pi), -most, most)
        self.turn += (wish - self.turn) * np.minimum(dt / (self.SETTLE * (1 - .7 * urgent)), 1.0)
        m.turn[:], m.urgent[:] = self.turn, urgent
        m.speed[:] = s.want_speed
        steep = s.slope()
        m.climb[:] = np.clip(.9 * (s.want_depth - sw.X[:, 1]), -steep, steep)
        m.act(dt)
        _press(sw.X, sw.xi[:, :3], fwd, s.fore, s.aft, s.len, self.spine.mass, s._L, s.stop, self.STIFF, *s._near, s._m, s.t - self.looked,
               self.f_head, self.f_tail, s._held, s._touched)
        self.push[self.head], self.push[self.tail] = self.f_head, self.f_tail
        sw.step(dt, push=self.push)
        R = sw.R
        s.pos = sw.X                                                     # the same array: the rules read where the water has put each fish
        s.yaw, s.pitch, s.roll, s.turn = yaw, m.pitch.copy(), -m.roll, m.yawing.copy()    # its heading with the beat's swing evened out: what it steers by
        s.speed = np.maximum(m.u, .02)
        s.phase, s.bend, s.amp = self.spine.phase, self.spine.bend, self.swing * self.spine.amp
        s.att = (np.arctan2(-R[:, 0, 2], R[:, 2, 2]), np.arcsin(np.clip(-R[:, 1, 2], -1, 1)), np.arctan2(-R[:, 1, 0], R[:, 1, 1]))      # the frame itself, swing and all


class School:
    def __init__(self, row: dict, tank: dict, seed: int, names: list[str] = (), body: bool = False):
        """names: the big animals' species, in the order `step` is given them (for the berth each is owed). body: the fish move only by their
        own bodies (Bodies); else by `advance`."""
        self.row, self.n = row, row["count"]
        n, rng = self.n, np.random.default_rng([seed, 4, row["id"]])
        self.rng = rng
        self.variant, self.len = members(row, seed)
        self.beat = beat(self.len, row)
        self.fore, self.aft = pivot() * self.len, (1 - pivot()) * self.len       # from its origin to the snout and to the tail's tip
        self.floor, self.surface = tank["floor"], tank["surface"]
        self.w = row["weights"]
        self.k = min(row["neighbours"], n - 1)
        self.apart, self.reach, self.see2 = row["apart"] * self.len, row["reach"], row["see"] ** 2
        self.cruise = rng.uniform(*row["speed"], n)                     # each one's own easy pace, for life
        self.hard, self.lead = float(row["berth"]["touch"]), float(row["berth"]["lead_s"])       # `lead_s`: it also keeps clear of where a big animal will be then
        self.stop = float(row["berth"]["stop"])                         # `touch`: where the push away is full; `stop`: where the last resort acts
        self.berth = np.array([row["berth"].get(k, row["berth"]["other"]) for k in names])
        self.fear = np.array([row["fear"].get(k, row["fear"]["other"]) for k in names])
        cx, cz, a, b = row["ring"]
        q = rng.uniform(0, 2 * np.pi)                                    # they begin together, somewhere on their way round
        mid = np.array([cx + .8 * a * np.cos(q), np.mean(row["level"]), cz + .8 * b * np.sin(q)])
        self.pos = mid + rng.normal(0, 1, (n, 3)) * (1.6, .45, 1.6)
        self.pos[:, 1] = np.clip(self.pos[:, 1], self.floor + .6, self.surface - .5)
        for c, (lo, hi) in ((0, row["walls"]["x"]), (2, row["walls"]["z"])):      # in the water it keeps to: not dealt a place against the glass
            self.pos[:, c] = np.clip(self.pos[:, c], lo + row["walls"]["turn_m"], hi - row["walls"]["turn_m"])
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
        self.t = 0.0
        self._touched, self._held = np.zeros(5, np.int64), np.zeros((5, n), bool)        # times the last resort began to hold a fish
        self._outline = {}                                               # big animal -> [its outline in its own body's frame, when asked for]
        self._o = [np.zeros((n, 3)) for _ in range(4)] + [np.zeros(n, np.int64), np.zeros(n, np.int64)]
        most = n * max(len(names), 1)                                    # for `limits`: each fish near a big animal at the last look
        self._near, self._m = (np.zeros(most, np.int64), np.zeros((most, 3)), np.zeros((most, 3)), np.zeros((most, 3))), 0
        self._last = -1.0                                                # when an outline was last asked for
        self._least = np.full((max(len(names), 1), 1), 9.0)             # each big animal's nearest fish at the last look, skin to fish
        wl, ww, pl = row["walls"], row["weights"], row.get("pilot") or {}
        self._K = np.array([cx, cz, a, b, row["sense"], ww["round"], ww["align"], ww["together"], ww["apart"], ww["stray"], ww["level"], row["loose_m"],
                            wl["turn_m"], wl["x"][0], wl["x"][1], wl["z"][0], wl["z"][1], self.floor + wl["sand"], self.surface - wl["top"], row["rise_m"],
                            row["burst"], pl.get("pull", 0.0), *row["level"], *row["ring_scale"], row["tau_s"]], float)
        self._L = np.array([wl["glass"], wl["x"][0] - .3, wl["x"][1] + .3, wl["z"][0] - .3, self.floor + .05, self.surface - .05], float)
        self.amp, self.att = None, None                                  # on its own body: the beat's strength and the frame's true attitude, for the wire
        self._warm()
        self.body = Bodies(self) if body else None

    def _warm(self) -> None:
        """Compile (or load from disk) the loops now, not at the first look: on copies, so nothing moves."""
        c = lambda x: x.copy()
        f, z3 = self.fwd(), np.zeros((self.n, 3))
        _flock(self.pos, f, self.apart, float(self.reach), float(self.see2), self.k, *[c(o) for o in self._o])
        _berth(self.pos, f, self.fore, self.aft, self.pos, np.zeros(3), np.zeros(3), 0.0, self.host, 0, 1.0, self.hard, 1.0, 0.0, self.lead, c(z3), np.zeros(self.n),
               *[c(o) for o in self._near], 0, np.ones(1))
        _wish(self.pos, f, z3, z3, z3, z3, np.zeros(self.n, np.int64), np.zeros(self.n, np.int64), z3, np.zeros(self.n), c(self.level), c(self.wide), c(self.stray),
              np.zeros((self.n, 4)), self.host, self.target, self.pace, self.cruise, self._K, .05, np.zeros(self.n), np.zeros(self.n), np.zeros(self.n))
        _stop(c(self.pos), f, self.fore, self.aft, self.len, self._L, self.stop, *self._near, 0, 1 / 60, np.zeros((5, self.n), bool), np.zeros(5, np.int64))
        _press(self.pos, z3, f, self.fore, self.aft, self.len, self.len, self._L, self.stop, 10.0, *self._near, 0, 0.0, c(z3), c(z3), np.zeros((5, self.n), bool),
               np.zeros(5, np.int64))

    @property
    def touched(self) -> dict:
        return dict(zip(("glass", "walls", "sand", "surface", "outline"), (int(v) for v in self._touched)))

    # ------------------------------------------------------------------------------------------------ what it is

    def slope(self) -> np.ndarray:
        """The steepest it will go up or down just now: a shallow slope unhurried (the row's `pitch_calm`, 15 degrees if it has none), up to
        the row's `pitch` with a big animal on it."""
        calm = min(self.row.get("pitch_calm", .26), self.row["pitch"])
        return calm + (self.row["pitch"] - calm) * np.clip(self.alarm, 0, 1)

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
        apart, align, among, far, seen, known = self._o
        _flock(p, f, self.apart, float(self.reach), float(self.see2), self.k, apart, align, among, far, seen, known)
        _wish(p, f, apart, align, among, far, seen, known, self.avoid, self.alarm, self.level, self.wide, self.stray, self.rng.normal(0, 1, (self.n, 4)),
              self.host, self.target, self.pace, self.cruise, self._K, dt, self.want_yaw, self.want_depth, self.want_speed)

    def _animals(self, animals: list, dt: float) -> None:
        """Part of `wants`: the berth from each big animal's true outline and from where it will be (`avoid`, `alarm`); and the pilots choose,
        keep and leave their hosts (`target`, `pace`)."""
        p, row = self.pos, self.row
        self.avoid[:] = 0.0
        self.alarm *= np.exp(-dt / .8)
        self._m = 0
        if not animals:
            return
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
        f = self.fwd() * self.speed[:, None]
        gap = p[None, :, :] - at[:, None, :]
        nearest = np.einsum("ajk,ajk->aj", gap, gap).min(1)             # each animal's nearest fish, middle to middle, squared
        hosts = set(self.host[self.pilot].tolist())
        order = sorted(range(len(animals)), key=lambda j: self._outline[j][1] if j in self._outline else -1.0)      # the stalest outline first
        for j in order:
            a = animals[j]
            if j in hosts:
                mine = self.host == j
                if a.do != a.idle:                                       # it is off to do something no small fish keeps up with
                    self.until[mine] = 0.0
                ahead, up, right = -a.A[:, 2], a.A[:, 1], a.A[:, 0]
                self.target[mine] = (a.pos + ahead * (.5 * a.bl + pil["ahead"]) + right * (self.side[mine, :1] * pil["beside"])
                                     - up * (pil["below"] * self.side[mine, 1:]))
                self.pace[mine] = a.speed
            reach = .7 * a.span + self.berth[j] + 1.0 + (a.speed + row["speed"][1]) * self.lead
            if nearest[j] >= reach * reach:
                continue
            kept = self._outline.get(j)
            wait = CLOSE_S if self._least[j, 0] < self.hard + .5 else FRESH_S         # a fish right by it: its outline as it is now
            if kept is None or self.t - kept[1] >= wait - 1e-9:
                if self.t - self._last >= wait - 1e-9:
                    kept = self._outline[j] = [np.ascontiguousarray((a.hull()[:, :3] - a.pos) @ a.A), self.t]
                    self._last = self.t
                elif kept is None:                                       # its turn comes: it is still a berth and a metre away
                    continue
            self._least[j, 0] = 9.0
            self._m = _berth(p, f, self.fore, self.aft, kept[0] @ a.A.T + a.pos, a.pos, -a.A[:, 2] * a.speed, reach * reach, self.host, j, float(self.berth[j]), self.hard,
                             float(self.w["berth"]), float(self.fear[j]), self.lead, self.avoid, self.alarm, *self._near, self._m, self._least[j])

    # ------------------------------------------------------------------------------------------------ the last resort

    def limits(self, dt: float) -> None:
        """What steering did not prevent: a fish is stopped at the glass, the walls, the sand, the surface and a big animal's skin. Each time
        this begins to hold a fish is counted in `touched`."""
        _stop(self.pos, self.fwd(), self.fore, self.aft, self.len, self._L, self.stop, *self._near, self._m, dt, self._held, self._touched)

    def step(self, dt: float, animals: list = (), tick: int = 0) -> None:
        self.t += dt
        if tick % THINK == 0:
            self.wants(animals, THINK * dt)
        if self.body is not None:
            if tick % THINK == 0:
                self.body.looked = self.t
            self.body.step(self, dt)
            return
        advance(self, dt)
        if tick % THINK == 1:                                            # a fish moves 6 cm at most between these
            self.limits(dt)

    # ------------------------------------------------------------------------------------------------ the wire

    def write(self, rec: np.ndarray, teleported: np.ndarray) -> None:
        """Its fish into their rows of the state message (protocol.REC). The record is the sharks': phase the tail beat in turns; amp its
        strength, 1 = flat out (on its own body: the spine's own beat, 1 = the full drawn swing, 0 = a glide); bend the spine's turn from snout
        to tail tip, 1 = 1.3 rad to the right. On its own body the attitude is the frame's own, the beat's swing in it."""
        q = P.unreal_quat(self.yaw, self.pitch, self.roll) if self.att is None else P.unreal_quat(*self.att)
        q = np.where(q[:, 3:] < 0, -q, q)
        rec["p"] = P.unreal_pos(self.pos)
        rec["q"] = np.rint(q * 32767)
        rec["phase"] = (self.phase % 1.0 * 65536).astype(np.int64) & 0xFFFF
        rec["amp"] = np.rint((np.clip(self.speed / (self.cruise * self.row["burst"]), .3, 1.0) if self.amp is None else np.clip(self.amp, 0, 1)) * 255)
        rec["bend"] = np.rint(np.clip(self.bend / 1.3, -1, 1) * 127)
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
        School(r, {"floor": -1.6, **scene["tank"]}, 0, ["manta"])
    print(f"the school's compiled loops are ready ({time.time() - t:.1f} s)" if rows else "no school in that scene file")
