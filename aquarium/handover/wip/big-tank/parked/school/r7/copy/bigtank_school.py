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
  _ahead          keeping apart, for both: each fish looks up to three seconds ahead for where its neighbours' bodies will be and changes its wishes
                  in time: a turn, a slope or its pace, the least that will do, and it keeps to what it chose. A touch about to happen gets a flick.
                  A third of the fish decide at each step.
Nothing moves a fish sideways, ever (owner, 24 Dec: animals look ahead, they do not slide apart): moved along its path it goes only where its
nose points, and no further when that is the glass, the sand or the surface; on its own body only those, and the walls, push back (`_press`).
Where steering failed is counted (`_count`; per fish-minute in `report`), not put right.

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
LONG = 1.5               # how much further off a neighbour ahead or behind is kept than one beside (`_flock`)
FLICK = 0.7              # a touch of skins nearer than this many seconds off gets a flick (`_ahead`): it turns faster than it otherwise would
DART = .45                 # seconds a fast start lasts: one bend and the stroke out of it (`_dart`)
BALL, KEEP, COMES = .25, .30, .8            # metres: a big animal's skin near a fish, as round as a ball of this radius; the water it keeps from it; seconds that skin goes on as it moves now
EDGE = 1.5                                                               # seconds: a way that ends at the glass sooner than this counts against itself
WATER = .3                                                               # metres of water a fish leaves between itself and a rock
START = .5                                                               # metres a fish is put from a big animal's outline when a tank begins
SEES = 4.0                                                               # seconds ahead it looks for one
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
    """Room for `most` fish near something at a look: which fish, its nearest point, that thing's drift, how near is too near."""
    return np.zeros(most, np.int64), np.zeros((most, 3)), np.zeros((most, 3)), np.zeros(most)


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
def _between(ex, ey, ez, ax, ay, az, fa, aa, bx, by, bz, fb, ab):
    """From the nearest place on the second body's line (snout to tail tip) to the nearest on the first's: e from the second's middle to the first's;
    (a), (b) the ways they point; fore and aft of each."""
    b = ax * bx + ay * by + az * bz
    ci, cj = ax * ex + ay * ey + az * ez, bx * ex + by * ey + bz * ez
    den = 1.0 - b * b
    s = min(max((b * cj - ci) / den, -aa), fa) if den > 1e-6 else 0.0
    t = min(max(b * s + cj, -ab), fb)
    s = min(max(b * t - ci, -aa), fa)
    return ex + s * ax - t * bx, ey + s * ay - t * by, ez + s * az - t * bz


@njit(cache=True)
def _flock(p, f, apart, reach, see2, k, o_apart, o_align, o_among, o_far, o_seen, o_known, gap, fore, aft, wide, speed, soon):
    """For each fish, from its k nearest: the push apart (the nearer the much harder), the way they point and the way to their middle (those
    within `reach`, and how many those are); and the sum of the places of all it can see (within sqrt(see2)) with their number.
    The push apart sets the school's spacing; not touching is `_ahead`'s. gap 0: it is between middles. Else it is between bodies: each fish wants
    `gap` metres of water between its skin and the next one's, wherever on them that is, so one can swim close beside another but not close
    behind its tail; and it minds four more of those round it than it follows. soon: seconds: it minds as well where the two will be to each other that
    much later, if that is nearer: it begins to give way to one that is closing on it, and not to one that is leaving."""
    n = p.shape[0]
    heeds = k
    if gap > 0:
        k = min(k + 4, n - 1)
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
        ax = ay = az = lx = ly = lz = mx = my = mz = 0.0
        known = 0
        for c in range(k):
            j = bj[c]
            if j < 0:
                continue
            d = math.sqrt(bd[c])
            dx, dy, dz = p[i, 0] - p[j, 0], p[i, 1] - p[j, 1], p[i, 2] - p[j, 2]
            if gap > 0:
                vx, vy, vz = _between(dx, dy, dz, f[i, 0], f[i, 1], f[i, 2], fore[i], aft[i], f[j, 0], f[j, 1], f[j, 2], fore[j], aft[j])
                line = max(math.sqrt(vx * vx + vy * vy + vz * vz), 1e-4)
                if soon > 0:
                    gx_, gy_, gz_ = _between(dx + soon * (speed[i] * f[i, 0] - speed[j] * f[j, 0]), dy + soon * (speed[i] * f[i, 1] - speed[j] * f[j, 1]),
                                             dz + soon * (speed[i] * f[i, 2] - speed[j] * f[j, 2]), f[i, 0], f[i, 1], f[i, 2], fore[i], aft[i], f[j, 0], f[j, 1], f[j, 2], fore[j], aft[j])
                    then = max(math.sqrt(gx_ * gx_ + gy_ * gy_ + gz_ * gz_), 1e-4)
                    if then < line:                                      # (which way out: from the one it has now to the one it will have, half each, or two that cross would swap sides)
                        vx, vy, vz = vx / line + gx_ / then, vy / line + gy_ / then, vz / line + gz_ / then
                        line = then
                        size = max(math.sqrt(vx * vx + vy * vy + vz * vz), 1e-4)
                        vx, vy, vz = vx * line / size, vy * line / size, vz * line / size
                near = min(max(gap / max(line - .5 * (wide[i] + wide[j]), .02) - 1.0, 0.0), 6.0) / line
                ax, ay, az = ax + vx * near, ay + vy * near, az + vz * near
                if c < heeds and d < reach:
                    lx, ly, lz = lx + f[j, 0], ly + f[j, 1], lz + f[j, 2]
                    mx, my, mz = mx - dx, my - dy, mz - dz
                    known += 1
                continue
            on = dx * f[i, 0] + dy * f[i, 1] + dz * f[i, 2]              # a body is long: one ahead or behind wants more room than one beside
            near = min(max(apart[i] / max(math.sqrt(bd[c] - (1 - 1 / LONG ** 2) * on * on), .05) - 1.0, 0.0), 6.0) / max(d, 1e-6)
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
def _miss(ex, ey, ez, ax, ay, az, fa, aa, bx, by, bz, fb, ab, wa, da, wb, db):
    """The water between two bodies' skins: e from the second's middle to the first's; (a), (b) the ways they point; fore, aft, width and depth of each.
    From the nearest places on their lines, snout to tail tip, less each body's half thickness that way (deeper than it is wide)."""
    b = ax * bx + ay * by + az * bz
    ci, cj = ax * ex + ay * ey + az * ez, bx * ex + by * ey + bz * ez
    den = 1.0 - b * b
    s = min(max((b * cj - ci) / den, -aa), fa) if den > 1e-6 else 0.0
    t = min(max(b * s + cj, -ab), fb)
    s = min(max(b * t - ci, -aa), fa)
    vx, vy, vz = ex + s * ax - t * bx, ey + s * ay - t * by, ez + s * az - t * bz
    g = math.sqrt(vx * vx + vy * vy + vz * vz)
    up = abs(vy) / max(g, 1e-4)
    return g - .5 * (wa + wb + up * (da - wa + db - wb))


# what a fish may do about a touch it sees coming: turn by (radians), slope by (radians), pace (its wished speed times)
_WAYS = np.array([(0, 0, 1), (.2, 0, 1), (-.2, 0, 1), (.5, 0, 1), (-.5, 0, 1), (1.0, 0, 1), (-1.0, 0, 1), (1.7, 0, 1), (-1.7, 0, 1), (0, .22, 1), (0, -.22, 1), (0, 0, .5), (0, 0, .75),
                  (0, 0, 1.35), (.35, .2, 1), (-.35, .2, 1), (.35, -.2, 1), (-.35, -.2, 1), (.5, 0, .5), (-.5, 0, .5), (.7, 0, 1.35), (-.7, 0, 1.35)], float)


@njit(cache=True)
def _round_to(by, turning):
    """How far round to a heading (radians, + to the right): the short way, unless that is a long way too and it is already going round by the other."""
    by = (by + math.pi) % (2 * math.pi) - math.pi
    if abs(by) > 1.8 and by * turning < 0 and abs(turning) > .3:
        by -= math.copysign(2 * math.pi, by)
    return by


@njit(cache=True)
def _ahead(p, f, speed, fore, aft, wide, deep, g, m, part, AHEAD, clear, most, quick, slope, burst, cruise, y0, y1, L, yaw, depth, want, chose, o_yaw, o_depth, o_want, hurry, rocks, headway, rate, slowest, c_at, c_drift, c_out, c_water, turning):
    """A fish looks where it is going. For each of the first m fish (the rest: other schools' fish it can see): where will the others' bodies be when
    they are nearest to it within AHEAD seconds (the row's `ahead_s`), if it does as it wishes and they go on as they are? If any would then come
    within `clear` body widths of its skin, it does instead the least thing that avoids it: it turns a little or a lot, up or down a little, slower or
    faster (_WAYS), keeps to what it last chose, or goes straight on as it is; each weighed by how far it is from the wish and by what it would still
    brush, the sooner the worse. The glass (L: as `_count`) counts as a body does: two fish side by side at the glass would else
    each find straight on the safest way, and neither would ever turn. So does a rock (`_round`).
    g: the way each will be heading once the turn it is in is done (a fish reads its neighbour's turn). part: a third of the fish decide at each step,
    so each sees what its neighbours have just begun to do. yaw, depth, want: its three wishes; o_yaw, o_depth, o_want: what it goes for instead.
    chose: the heading, slope and pace it last went for: it keeps to them unless another way is clearly better, so it does not dither. hurry: 0, up to
    1 for a touch about to happen: it flicks round. slowest: the least pace it brakes to, of its cruise: below about half of it a body
    has no way on to turn with. c_at, c_drift, c_out,
    c_water: the place on a big animal's skin that comes nearest it (`_comes`): a way that ends there counts as one that ends in another fish, and more. Nothing here moves a fish: it only ever goes where its nose points."""
    n = p.shape[0]
    MANY = 10
    who, soon = np.empty(MANY, np.int64), np.empty(MANY)
    for i in range(part, m, THINK):
        hurry[i] = 0.0
        o_yaw[i], o_depth[i], o_want[i] = yaw[i], depth[i], want[i]
        slope0 = min(max(.9 * (depth[i] - p[i, 1]), -slope[i]), slope[i])
        cp = math.cos(slope0)
        gx, gy, gz = math.sin(yaw[i]) * cp * want[i], math.sin(slope0) * want[i], -math.cos(yaw[i]) * cp * want[i]
        # those worth a thought: by middles alone, whom would it pass near, and when (going as it wishes, or as it now goes)
        kept, size = 0, max(fore[i], aft[i])
        for j in range(n):
            if j == i:
                continue
            dx, dy, dz = p[i, 0] - p[j, 0], p[i, 1] - p[j, 1], p[i, 2] - p[j, 2]
            d2 = dx * dx + dy * dy + dz * dz
            span = size + max(fore[j], aft[j]) + (1 + clear) * wide[i]
            far = span + AHEAD * (want[i] + speed[j])
            if d2 > far * far:
                continue
            first = 9.0
            for way in range(2):
                if way == 0:
                    rx, ry, rz = gx - speed[j] * g[j, 0], gy - speed[j] * g[j, 1], gz - speed[j] * g[j, 2]
                else:
                    rx, ry, rz = speed[i] * g[i, 0] - speed[j] * g[j, 0], speed[i] * g[i, 1] - speed[j] * g[j, 1], speed[i] * g[i, 2] - speed[j] * g[j, 2]
                t = min(max(-(dx * rx + dy * ry + dz * rz) / max(rx * rx + ry * ry + rz * rz, 1e-6), 0.0), AHEAD)
                ex, ey, ez = dx + rx * t, dy + ry * t, dz + rz * t
                if ex * ex + ey * ey + ez * ez < span * span:
                    first = min(first, t)
            if first > AHEAD:
                continue
            c = kept if kept < MANY else MANY - 1
            if kept == MANY and soon[c] <= first:
                continue
            while c > 0 and soon[c - 1] > first:
                who[c], soon[c] = who[c - 1], soon[c - 1]
                c -= 1
            who[c], soon[c] = j, first
            kept = min(kept + 1, MANY)
        comes = c_water[i] < 1.0
        if kept == 0 and not comes:
            chose[i, 0], chose[i, 1], chose[i, 2] = yaw[i], slope0, 1.0
            continue
        now = math.atan2(f[i, 0], -f[i, 2])
        best, pick, when = 1e18, 0, 9.0
        most_v = 1e9                                                     # the one swimming the same way straight ahead of it: it closes on that one no faster than would
        if headway > 0:                                                  # take `headway` seconds to reach its tail, whoever is behind (0: this rule is off)
            for c in range(kept):
                j = who[c]
                dx, dy, dz = p[j, 0] - p[i, 0], p[j, 1] - p[i, 1], p[j, 2] - p[i, 2]
                on = dx * f[i, 0] + dy * f[i, 1] + dz * f[i, 2]
                same = f[i, 0] * f[j, 0] + f[i, 1] * f[j, 1] + f[i, 2] * f[j, 2]
                if on > 0 and same > .6 and dx * dx + dy * dy + dz * dz - on * on < (wide[i] + wide[j]) ** 2:
                    most_v = min(most_v, max(speed[j] * same + (on - fore[i] - aft[j] - .5 * wide[i]) / headway, slowest * cruise[i]))
        for c in range(kept):                                            # skins that will really meet, as both go now: when? (only that is worth a flick)
            if soon[c] > 2 * FLICK:
                break
            j = who[c]
            dx, dy, dz = p[i, 0] - p[j, 0], p[i, 1] - p[j, 1], p[i, 2] - p[j, 2]
            rx, ry, rz = speed[i] * g[i, 0] - speed[j] * g[j, 0], speed[i] * g[i, 1] - speed[j] * g[j, 1], speed[i] * g[i, 2] - speed[j] * g[j, 2]
            was = _miss(dx, dy, dz, f[i, 0], f[i, 1], f[i, 2], fore[i], aft[i], f[j, 0], f[j, 1], f[j, 2], fore[j], aft[j], wide[i], deep[i], wide[j], deep[j])
            for q in range(1, 5):
                t = q * FLICK / 4
                water = _miss(dx + rx * t, dy + ry * t, dz + rz * t, g[i, 0], g[i, 1], g[i, 2], fore[i], aft[i], g[j, 0], g[j, 1], g[j, 2], fore[j], aft[j],
                              wide[i], deep[i], wide[j], deep[j])
                if water < .2 * wide[i] and water < was - .02:
                    when = min(when, t)
                    break
        rush = min(1.25 - when / FLICK, 1.0) if when < 9.0 else 0.0
        last = _WAYS.shape[0]                                            # (one way more: what it last chose, again)
        for q in range(last + 2):
            w = 0 if q == 0 else (last + q - 1 if q < 3 else q - 2)
            if w < last:
                by, up, pace = _WAYS[w, 0], _WAYS[w, 1], _WAYS[w, 2]
            else:
                by = (chose[i, 0] - yaw[i] + math.pi) % (2 * math.pi) - math.pi
                up, pace = chose[i, 1] - slope0, chose[i, 2]
                if w > last:                                             # (and another: straight on, as it is going now)
                    by, up, pace = (now - yaw[i] + math.pi) % (2 * math.pi) - math.pi, -slope0, 1.0
            go = min(max(want[i] * pace, slowest * cruise[i]), burst * cruise[i])
            sl = min(max(slope0 + up, -slope[i] - .1), slope[i] + .1)
            if (up < 0 and p[i, 1] < y0) or (up > 0 and p[i, 1] > y1):
                continue
            a = yaw[i] + by
            cp = math.cos(sl)
            nx, ny, nz = math.sin(a) * cp, math.sin(sl), -math.cos(a) * cp
            turn = _round_to(a - now, turning[i])
            back = .6 * min(abs(turning[i]), 1.0) if turn * turning[i] < 0 and abs(turn) > .3 else 0.0       # turning back from a turn it is in
            by_half, turn = .5 * turn, abs(turn)
            if rate[i] > 0:                                              # how long the turn takes a body: `rate` is what its own can do just now
                late = min(.5 / quick + .2 + .5 * turn / rate[i], 2.0)
            else:                                                        # (moved along its path: a heading follows its wish by 1/quick; a big turn at most a second)
                late = min(max(1 / quick, .5 / quick + .5 * turn / most) / (1 + rush), 1.0)
            half = now + by_half
            ch = math.cos(.5 * (sl + math.asin(min(max(f[i, 1], -1.0), 1.0))))
            hx, hy, hz = math.sin(half) * ch, .5 * (ny + f[i, 1]), -math.cos(half) * ch
            off = abs((a - chose[i, 0] + math.pi) % (2 * math.pi) - math.pi)
            cost = back + .5 * abs(by) + .8 * abs(up) + .4 * abs(pace - 1.0) + .4 * off + .5 * abs(sl - chose[i, 1]) + .3 * abs(pace - chose[i, 2])
            if nz > .05:                                                 # the glass, if that way ends there
                t = max(-L[0] - p[i, 2] - fore[i] * nz, 0.0) / (nz * go)
                if t < EDGE:
                    cost += 4.0 * (1 - t / EDGE) * min(4 * nz, 1.0)
            for k in range(rocks.shape[0]):                              # and a rock, if that way does not clear it
                if min(p[i, 1], p[i, 1] + sl * (fore[i] + EDGE * go)) > rocks[k, 3] + .1 + .5 * deep[i]:
                    continue
                s0, s1 = _along(p[i, 0], p[i, 2], math.sin(a), -math.cos(a), rocks[k], .15 + .5 * wide[i])
                gap = max(s0 - fore[i], 0.0)
                if s0 <= s1 and s1 > 0 and gap < 2 * EDGE * go and p[i, 1] + sl * gap < rocks[k, 3] + .1 + .5 * deep[i]:
                    cost += 5.0 * (1 - gap / (2 * EDGE * go))
            first = 9.0
            if comes:                                                    # the skin near it, as a ball that lies just under that place and moves with it
                dx, dy, dz = p[i, 0] - c_at[i, 0] + BALL * c_out[i, 0], p[i, 1] - c_at[i, 1] + BALL * c_out[i, 1], p[i, 2] - c_at[i, 2] + BALL * c_out[i, 2]
                t0, worst = 0.0, 0.0
                for leg in range(3):
                    if leg == 0:
                        ux, uy, uz, go_, t1 = f[i, 0], f[i, 1], f[i, 2], speed[i], .5 * late
                    elif leg == 1:
                        ux, uy, uz, go_, t1 = hx, hy, hz, .5 * (speed[i] + go), 1.5 * late
                    else:
                        ux, uy, uz, go_, t1 = nx, ny, nz, go, 1.5 * late + .2
                    t1 = min(t1, COMES)                                  # (a wing does not go on that way for longer)
                    if t1 <= t0:
                        break
                    rx, ry, rz = go_ * ux - c_drift[i, 0], go_ * uy - c_drift[i, 1], go_ * uz - c_drift[i, 2]
                    t = min(max(-(dx * rx + dy * ry + dz * rz) / max(rx * rx + ry * ry + rz * rz, 1e-6), 0.0), t1 - t0)
                    water = _miss(dx + rx * t, dy + ry * t, dz + rz * t, ux, uy, uz, fore[i], aft[i], 0.0, 1.0, 0.0, 0.0, 0.0, wide[i], deep[i], 2 * BALL, 2 * BALL)
                    if water < KEEP:
                        worst = max(worst, min(1.0 - water / KEEP, 2.0) ** 2 * (1.15 - min((t0 + t) / AHEAD, 1.0)))
                        first = min(first, t0 + t)
                    dx, dy, dz, t0 = dx + rx * (t1 - t0), dy + ry * (t1 - t0), dz + rz * (t1 - t0), t1
                cost += 8.0 * worst
            for c in range(kept):
                if cost >= best:
                    break
                j = who[c]
                vx, vy, vz = speed[j] * g[j, 0], speed[j] * g[j, 1], speed[j] * g[j, 2]
                dx, dy, dz = p[i, 0] - p[j, 0], p[i, 1] - p[j, 1], p[i, 2] - p[j, 2]
                room, worst = clear * .5 * (wide[i] + wide[j]), 0.0
                on = dx * f[i, 0] + dy * f[i, 1] + dz * f[i, 2]
                if pace < 1 and on > .5 * aft[i] and dx * dx + dy * dy + dz * dz - on * on < (2 * room) ** 2:
                    cost += .8                                           # one close behind: it is no use braking in front of it
                if pace > 1 and on < -.5 * fore[i] and dx * dx + dy * dy + dz * dz - on * on < (2 * room) ** 2:
                    cost += .8                                           # nor hurrying up behind one ahead
                # three legs: on as it points now, half way round, and on its new heading (a turn cuts its corner, and that is where tails are clipped)
                t0 = 0.0
                for leg in range(3):
                    if leg == 0:
                        ux, uy, uz, go_, t1 = f[i, 0], f[i, 1], f[i, 2], speed[i], .5 * late
                    elif leg == 1:
                        ux, uy, uz, go_, t1 = hx, hy, hz, .5 * (speed[i] + go), 1.5 * late
                    else:
                        ux, uy, uz, go_, t1 = nx, ny, nz, go, max(AHEAD, 1.5 * late + .2)
                    rx, ry, rz = go_ * ux - vx, go_ * uy - vy, go_ * uz - vz
                    t = min(max(-(dx * rx + dy * ry + dz * rz) / max(rx * rx + ry * ry + rz * rz, 1e-6), 0.0), t1 - t0)
                    ex, ey, ez = dx + rx * t, dy + ry * t, dz + rz * t
                    if ex * ex + ey * ey + ez * ez > (size + max(fore[j], aft[j]) + .5 * (wide[i] + wide[j]) + .5 * (deep[i] + deep[j]) + room) ** 2:
                        dx, dy, dz, t0 = dx + rx * (t1 - t0), dy + ry * (t1 - t0), dz + rz * (t1 - t0), t1       # too far off to touch: no need to look closer
                        continue
                    water = _miss(dx + rx * t, dy + ry * t, dz + rz * t, ux, uy, uz, fore[i], aft[i], g[j, 0], g[j, 1], g[j, 2], fore[j], aft[j],
                                  wide[i], deep[i], wide[j], deep[j])
                    if water < room:
                        worst = max(worst, min(1.0 - water / room, 2.0) ** 2 * (1.15 - min((t0 + t) / AHEAD, 1.0)))      # (a touch matters far more than a brush)
                        first = min(first, t0 + t)
                    dx, dy, dz, t0 = dx + rx * (t1 - t0), dy + ry * (t1 - t0), dz + rz * (t1 - t0), t1
                cost += 4.0 * worst
            if w == 0:
                if first > AHEAD:                                        # what it wishes touches nobody
                    pick = 0
                    break
            if cost < best:
                best, pick = cost, w
        hurry[i] = rush
        if pick == 0:
            chose[i, 0], chose[i, 1], chose[i, 2] = yaw[i], slope0, 1.0
            o_want[i] = min(want[i], most_v)
            continue
        if pick < last:
            by, up, pace = _WAYS[pick, 0], _WAYS[pick, 1], _WAYS[pick, 2]
        elif pick == last:
            by = (chose[i, 0] - yaw[i] + math.pi) % (2 * math.pi) - math.pi
            up, pace = chose[i, 1] - slope0, chose[i, 2]
        else:
            by, up, pace = (now - yaw[i] + math.pi) % (2 * math.pi) - math.pi, -slope0, 1.0
        o_yaw[i] = yaw[i] + by
        chose[i, 0], chose[i, 1], chose[i, 2] = o_yaw[i], min(max(slope0 + up, -slope[i] - .1), slope[i] + .1), pace
        o_want[i] = min(max(want[i] * pace, slowest * cruise[i]), burst * cruise[i], most_v)
        o_depth[i] = p[i, 1] + min(max(slope0 + up, -slope[i] - .1), slope[i] + .1) / .9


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
def _berth(p, vel, fore, aft, H, rough, cover, apos, avel, reach2, host, j, berth, hard, weight, fear, lead, stop, avoid, alarm, n_idx, n_at, n_drift, n_stop, m, least, dread, held, f, low, top, need):
    """One big animal (its outline H, where it is and how it moves) against every fish within reach: the push away from the nearest point
    of its outline now, and from the nearest as they will stand to each other `lead` seconds on, and outward from the line it travels along (a fish
    over a manta's wing goes out past the tip, not only up); a shark frightens, and any skin within about a metre makes a fish quicken. A pilot keeps only a
    little clear of its own host. Distances are from the skin to the nearest part of the fish: its snout or its tail tip if that points there. Each fish in reach is noted for `_stop` (which, its nearest point, the way out, the animal's drift), from
    place m on; returns the new count. dread (seconds; 0: off): it steers clear of all it sees coming, but is frightened only by what is that near in time. rough, cover: a few of H's points, and how far any of H's is from the nearest of them. least[0]: the least distance found, skin to fish."""
    q2 = np.empty(3)
    out = np.empty(3)
    an = max(math.sqrt(avel[0] ** 2 + avel[1] ** 2 + avel[2] ** 2), 1e-6)
    for i in range(p.shape[0]):
        rx, ry, rz = p[i, 0] - apos[0], p[i, 1] - apos[1], p[i, 2] - apos[2]
        if rx * rx + ry * ry + rz * rz >= reach2:
            continue
        mine = host[i] == j
        b = hard + .5 if mine else berth
        care = b + max(fore[i], aft[i]) + cover                          # by the rough outline first: most fish are nowhere near, now or soon
        # the nearest its way takes it to any of the rough outline between now and `lead` seconds on, both going on as they are
        vx, vy, vz = vel[i, 0] - avel[0], vel[i, 1] - avel[1], vel[i, 2] - avel[2]
        v2 = max(vx * vx + vy * vy + vz * vz, 1e-9)
        near0 = near1 = 1e18
        when = 0.0
        for q in range(rough.shape[0]):
            dx, dy, dz = p[i, 0] - rough[q, 0], p[i, 1] - rough[q, 1], p[i, 2] - rough[q, 2]
            d2 = dx * dx + dy * dy + dz * dz
            near0 = min(near0, d2)
            t = min(max(-(dx * vx + dy * vy + dz * vz) / v2, 0.0), lead)
            dx, dy, dz = dx + vx * t, dy + vy * t, dz + vz * t
            d2 = dx * dx + dy * dy + dz * dz
            if d2 < near1:
                near1, when = d2, t
                q2[0], q2[1], q2[2] = dx, dy, dz
        if min(near0, near1) > care * care:
            continue
        soon = max(math.sqrt(near1) - .5 * cover, 1e-3)                  # (the skin lies a little nearer than its rough points)
        on = (rx * avel[0] + ry * avel[1] + rz * avel[2]) / an          # outward from the line the animal travels along: the way out from over or under it
        out[0], out[1], out[2] = rx - on * avel[0] / an, ry - on * avel[1] / an, rz - on * avel[2] / an
        on = math.sqrt(out[0] ** 2 + out[1] ** 2 + out[2] ** 2)
        if need > 0 and on > 1e-6:                                       # out is up, and there is no water left above it (or down, and there is the sand): out to the side, then,
            left = min(max(((top - p[i, 1]) if out[1] > 0 else (p[i, 1] - low)) / need, 0.0), 1.0)      # square to the way the animal goes, the side it is on or already making for
            sx, sz = -avel[2] / an, avel[0] / an
            side = rx * sx + rz * sz + .8 * (f[i, 0] * sx + f[i, 2] * sz) + .8 * (held[i, 0] * sx + held[i, 2] * sz)
            flat = (1 - left) * abs(out[1]) * (1.0 if side >= 0 else -1.0)
            out[0], out[1], out[2] = out[0] + flat * sx, out[1] * left, out[2] + flat * sz
            on = math.sqrt(out[0] ** 2 + out[1] ** 2 + out[2] ** 2)
        now, at = _nearest(p[i], H, 1)
        sp = max(math.sqrt(vel[i, 0] ** 2 + vel[i, 1] ** 2 + vel[i, 2] ** 2) * max(now, 1e-6), 1e-9)
        c = -(vel[i, 0] * (p[i, 0] - H[at, 0]) + vel[i, 1] * (p[i, 1] - H[at, 1]) + vel[i, 2] * (p[i, 2] - H[at, 2])) / sp       # 1: its snout points at the skin
        ext = max(fore[i] * c, -aft[i] * c, 0.0)
        least[0] = min(least[0], now - ext)
        s0 = min(max((b - (now - ext)) / (b - hard), 0.0), 2.0)
        s1 = min(max((b - (soon - ext)) / (b - hard), 0.0), 1.5) * (1.0 - .3 * when / lead)
        # dead in line the way past it is no way at all, and would be another one at each look: it keeps to the side it has begun on (`held`)
        for c in range(3):
            q2[c] += .4 * held[i, c]
        far1 = max(math.sqrt(q2[0] ** 2 + q2[1] ** 2 + q2[2] ** 2), 1e-6)
        for c in range(3):
            away = (p[i, c] - H[at, c]) / max(now, 1e-6)
            aside = q2[c] / far1
            avoid[i, c] += weight * (away * (s0 * s0 + s0) + aside * s1 + (.7 * (s0 + s1) * out[c] / on if on > .2 else 0.0))
            n_at[m, c], n_drift[m, c] = H[at, c], avel[c]
        s1 = s1 * max(1 - when / dread, 0.0) if dread > 0 else s1
        if not mine:
            alarm[i] = max(alarm[i], fear * min(max(s0, s1), 1.0))
        if fear > 0 or mine:
            alarm[i] = max(alarm[i], min(max((max(s0, s1) - .4) / .4, 0.0), 1.0))   # any skin that near, its own host's too: it quickens to get clear
                                                                         # (not from what it has no fear of at all: a trevally among fusiliers)
        n_idx[m], n_stop[m] = i, stop                                   # (`stop`: nearer than this is counted, `_count`)
        m += 1
    return m


@njit(cache=True)
def _comes(p, vel, f, fore, aft, H, V, apos, reach2, mine, room, touch, weight, soon, avoid, alarm, at, drift, out, water, held):
    """Skin coming at a fish: a wing on its way down, a tail swinging round, a flank it is swimming into. H: a big animal's skin, V: how each place on it is
    moving, the body's own way, its turning and its beat together. Which place will be nearest to any part of the fish (snout to tail tip) within `soon`
    seconds, both going on as they are? Nearer than `room` it wants away from that place as it will be then, and it quickens; from `touch` on nothing
    else matters. mine: the fish that keep a place by this animal (they let it come half a metre nearer). at, drift, out, water: that place now, how
    it moves, the way out from it and how near it will be, for `_ahead`: the nearest of all the animals' for each fish."""
    for i in range(p.shape[0]):
        rx, ry, rz = p[i, 0] - apos[0], p[i, 1] - apos[1], p[i, 2] - apos[2]
        if rx * rx + ry * ry + rz * rz >= reach2:
            continue
        best, k, bx, by, bz = 1e18, -1, 0.0, 0.0, 0.0
        for q in range(H.shape[0]):
            dx, dy, dz = p[i, 0] - H[q, 0], p[i, 1] - H[q, 1], p[i, 2] - H[q, 2]
            if dx * dx + dy * dy + dz * dz > 9.0:
                continue
            vx, vy, vz = vel[i, 0] - V[q, 0], vel[i, 1] - V[q, 1], vel[i, 2] - V[q, 2]
            t = min(max(-(dx * vx + dy * vy + dz * vz) / max(vx * vx + vy * vy + vz * vz, 1e-6), 0.0), soon)
            for _ in range(2):                                           # as it is now, and at its nearest
                ex, ey, ez = dx + vx * t, dy + vy * t, dz + vz * t
                on = min(max(-(ex * f[i, 0] + ey * f[i, 1] + ez * f[i, 2]), -aft[i]), fore[i])
                ex, ey, ez = ex + on * f[i, 0], ey + on * f[i, 1], ez + on * f[i, 2]
                d2 = ex * ex + ey * ey + ez * ez
                if d2 < best:
                    best, k, bx, by, bz = d2, q, ex, ey, ez
                if t == 0.0:
                    break
                t = 0.0
        if k < 0:
            continue
        d = max(math.sqrt(best), 1e-3)
        if d < water[i]:
            water[i] = d
            at[i, 0], at[i, 1], at[i, 2] = H[k, 0], H[k, 1], H[k, 2]
            drift[i, 0], drift[i, 1], drift[i, 2] = V[k, 0], V[k, 1], V[k, 2]
            dx, dy, dz = p[i, 0] - H[k, 0], p[i, 1] - H[k, 1], p[i, 2] - H[k, 2]
            on = min(max(-(dx * f[i, 0] + dy * f[i, 1] + dz * f[i, 2]), -aft[i]), fore[i])
            dx, dy, dz = dx + on * f[i, 0], dy + on * f[i, 1], dz + on * f[i, 2]
            g = max(math.sqrt(dx * dx + dy * dy + dz * dz), 1e-6)
            out[i, 0], out[i, 1], out[i, 2] = dx / g, dy / g, dz / g
        width = max(room - (.5 if mine[i] else 0.0), touch + .1)
        s0 = min(max((width - d) / (width - touch), 0.0), 2.0)
        if s0 > 0:
            bx, by, bz = bx + .4 * held[i, 0] + .1 * out[i, 0], by + .4 * held[i, 1] + .1 * out[i, 1], bz + .4 * held[i, 2] + .1 * out[i, 2]      # (the side it has begun on: see `_berth`)
            d = max(math.sqrt(bx * bx + by * by + bz * bz), 1e-6)
            avoid[i, 0], avoid[i, 1], avoid[i, 2] = avoid[i, 0] + weight * (s0 * s0 + s0) * bx / d, avoid[i, 1] + weight * (s0 * s0 + s0) * by / d, avoid[i, 2] + weight * (s0 * s0 + s0) * bz / d
            alarm[i] = max(alarm[i], min(max((s0 - .4) / .4, 0.0), 1.0))


@njit(cache=True)
def _dart(p, f, v, fore, aft, wide, H, V, apos, reach2, mine, burst, cruise, slope, turn, near, soon, left, rest, go_yaw, go_slope, yaw, L):
    """The fast start of a startled fish (`berth.dart`). Skin closing on it, that will be within `near` metres of it inside `soon` seconds: it takes in once
    how all that skin is moving and what each way out would come to (a turn it can make in one stroke, up, level or down, at a burst), goes for the
    best and keeps to it for DART seconds: one hard bend and away. It is not steered while it lasts; if the skin is still coming when it is over, it
    starts again. left: seconds of it to go; rest: until it may again; go_yaw, go_slope: the way it chose. yaw: the way each is going."""
    n = p.shape[0]
    for i in range(n):
        if left[i] > 0 or rest[i] > 0 or mine[i]:
            continue
        rx, ry, rz = p[i, 0] - apos[0], p[i, 1] - apos[1], p[i, 2] - apos[2]
        if rx * rx + ry * ry + rz * rz >= reach2:
            continue
        # what is the nearest, now and then
        now = then = 1e18
        for q in range(0, H.shape[0], 2):
            for t in (0.0, .5 * soon, soon):
                dx, dy, dz = p[i, 0] + t * v[i] * f[i, 0] - H[q, 0] - t * V[q, 0], p[i, 1] + t * v[i] * f[i, 1] - H[q, 1] - t * V[q, 1], p[i, 2] + t * v[i] * f[i, 2] - H[q, 2] - t * V[q, 2]
                on = min(max(-(dx * f[i, 0] + dy * f[i, 1] + dz * f[i, 2]), -aft[i]), fore[i])
                dx, dy, dz = dx + on * f[i, 0], dy + on * f[i, 1], dz + on * f[i, 2]
                d2 = dx * dx + dy * dy + dz * dz
                if t == 0.0:
                    now = min(now, d2)
                else:
                    then = min(then, d2)
        if then > near * near or math.sqrt(now) - math.sqrt(then) < .15 * soon:      # (it is not closing: it is swimming beside it)
            continue
        slope0 = math.asin(min(max(f[i, 1], -1.0), 1.0))
        best = -1e9
        for a in range(7):
            by = (0.0, .35, -.35, .7, -.7, 1.1, -1.1)[a]
            for b in range(3):
                sl = min(max(slope0 + (0.0, .4, -.4)[b], -slope[i]), slope[i])
                x, y, z, go, least = p[i, 0], p[i, 1], p[i, 2], v[i], 9.0
                for k in range(8):                                       # a tenth of a second at a time: it comes round at `turn`, and gathers speed
                    t = .1 * (k + 1)
                    go += min(max(burst * cruise[i] - go, 0.0), .15)
                    h = yaw[i] + math.copysign(min(abs(by), turn * t), by)
                    u = slope0 + (sl - slope0) * min(t / .4, 1.0)
                    fx, fy, fz = math.sin(h) * math.cos(u), math.sin(u), -math.cos(h) * math.cos(u)
                    x, y, z = x + .1 * go * fx, y + .1 * go * fy, z + .1 * go * fz
                    if k % 2 == 0:
                        continue
                    d2 = 1e18
                    for q in range(0, H.shape[0], 2):
                        dx, dy, dz = x - H[q, 0] - t * V[q, 0], y - H[q, 1] - t * V[q, 1], z - H[q, 2] - t * V[q, 2]
                        on = min(max(-(dx * fx + dy * fy + dz * fz), -aft[i]), fore[i])
                        dx, dy, dz = dx + on * fx, dy + on * fy, dz + on * fz
                        d2 = min(d2, dx * dx + dy * dy + dz * dz)
                    least = min(least, math.sqrt(d2))
                    if z + fore[i] * fz > -L[0] - .15 or y + fore[i] * fy < L[4] + .15 or y + fore[i] * fy > L[5] - .15:
                        least = min(least, .1)                           # nor through the glass, the sand or the surface
                    for j in range(n):                                   # nor into one of its own beside it
                        if j != i:
                            dx, dy, dz = x - p[j, 0] - t * v[j] * f[j, 0], y - p[j, 1] - t * v[j] * f[j, 1], z - p[j, 2] - t * v[j] * f[j, 2]
                            if dx * dx + dy * dy + dz * dz < (3 * wide[i]) ** 2:
                                least = min(least, .25)
                worth = min(least, .8) - .05 * abs(by) - .05 * abs(sl - slope0)
                if worth > best:
                    best, go_yaw[i], go_slope[i] = worth, yaw[i] + by, sl
        left[i] = DART


@njit(cache=True)
def _with_them(p, avoid, near, share, own):
    """Clear of a big animal a school parts in a few streams, not in 48 ways: each fish goes partly the way it would itself and partly (`share`) the way
    those within `near` metres of it are going to, those nearest most. One that has no fright of its own begins to move with those that have. The
    nearer the danger is, the more it is its own affair. own: room to work in."""
    n = p.shape[0]
    own[:] = avoid
    for i in range(n):
        sx = sy = sz = sw = 0.0
        for j in range(n):
            dx, dy, dz = p[i, 0] - p[j, 0], p[i, 1] - p[j, 1], p[i, 2] - p[j, 2]
            d2 = dx * dx + dy * dy + dz * dz
            if j != i and d2 < near * near:
                w = 1 - math.sqrt(d2) / near
                sx, sy, sz, sw = sx + w * own[j, 0], sy + w * own[j, 1], sz + w * own[j, 2], sw + w
        if sw > 0:
            part = share * max(1 - math.sqrt(own[i, 0] ** 2 + own[i, 1] ** 2 + own[i, 2] ** 2) / 16, .3)
            avoid[i, 0], avoid[i, 1], avoid[i, 2] = own[i, 0] + part * (sx / sw - own[i, 0]), own[i, 1] + part * (sy / sw - own[i, 1]), own[i, 2] + part * (sz / sw - own[i, 2])


@njit(cache=True)
def _bolt(p, room, avoid, alarm, share, order, flee):
    """A fright runs through the school. A fish that bolts startles the ones beside it on the side it bolts to, `share` of its own fright, and they those
    beyond them, so the wave runs outward ahead of the bolting fish and the water it bolts into is already being left. Each goes the way the
    fright came, and away from the one it had it from: they fan out, and nobody bolts through his neighbour. It never runs back towards what
    frightened them, so it dies out. room: each fish's spacing (the reach is one and a half of it). order, flee: room to work in."""
    n = p.shape[0]
    m = 0
    for i in range(n):
        size = math.sqrt(avoid[i, 0] ** 2 + avoid[i, 1] ** 2 + avoid[i, 2] ** 2)
        for c in range(3):
            flee[i, c] = avoid[i, c] / max(size, 1e-9)
        if alarm[i] * share > .2 and size > .1:
            order[m] = i
            m += 1
    q = 0
    while q < m and m < n:                                               # those frightened by the animal itself, then those by them, and so on outward
        j = order[q]
        q += 1
        give = share * alarm[j]
        if give <= .2:
            continue
        for i in range(n):
            if alarm[i] >= give:
                continue
            dx, dy, dz = p[i, 0] - p[j, 0], p[i, 1] - p[j, 1], p[i, 2] - p[j, 2]
            d = math.sqrt(dx * dx + dy * dy + dz * dz)
            if d > 1.5 * room[i] or d < 1e-6 or dx * flee[j, 0] + dy * flee[j, 1] + dz * flee[j, 2] < .3 * d:
                continue
            ux, uy, uz = flee[j, 0] + dx / d, flee[j, 1] + dy / d, flee[j, 2] + dz / d
            size = max(math.sqrt(ux * ux + uy * uy + uz * uz), 1e-9)
            alarm[i] = give
            flee[i, 0], flee[i, 1], flee[i, 2] = ux / size, uy / size, uz / size
            for c in range(3):
                avoid[i, c] += 3.0 * give * flee[i, c]
            if m < n:
                order[m] = i
                m += 1


@njit(cache=True)
def _along(x, z, hx, hz, b, r):
    """Where the level line from (x, z) along (hx, hz) is over box b grown by r: from, to (metres along it; from > to: never)."""
    a, c = -1e9, 1e9
    for at, h, lo, hi in ((x, hx, b[0] - r, b[1] + r), (z, hz, b[4] - r, b[5] + r)):
        if abs(h) < 1e-6:
            if at < lo or at > hi:
                return 1e9, -1e9
            continue
        t0, t1 = (lo - at) / h, (hi - at) / h
        a, c = max(a, min(t0, t1)), min(c, max(t0, t1))
    return a, c


@njit(cache=True)
def _round(p, f, fore, aft, wide, deep, slope, rocks, yaw, depth, speed):
    """The rocks, once each fish has its three wishes: rocks is (m, 7): x0, x1, y0, y1, z0, z1 and which heap it belongs to (`heaps`); those near the
    school only. A fish takes a rock as it takes the sand, only sooner: it looks along the way it goes and the way it wishes to go, SEES seconds. A rock it
    can climb over in time is where its sand is, WATER above it; before one it cannot, it turns for the nearer side of the whole heap. It keeps to
    the side it has begun to turn to, for that is the nearer one from then on. Only wishes are changed: nothing here moves or pushes a fish."""
    m = rocks.shape[0]
    for i in range(p.shape[0]):
        x, y, z = p[i, 0], p[i, 1], p[i, 2]
        now = math.atan2(f[i, 0], -f[i, 2])
        sees = fore[i] + max(SEES * speed[i], 2.0)
        r = WATER + .5 * wide[i]
        for again in range(2):                                           # (turned from one heap, it may be looking at another)
            turned = False
            for k in range(m):
                b = rocks[k]
                need = b[3] + WATER + .5 * deep[i]
                if min(y, depth[i]) >= need:
                    continue
                if x < b[0] - r - sees or x > b[1] + r + sees or z < b[4] - r - sees or z > b[5] + r + sees:
                    continue
                for a in (now, yaw[i]):
                    s0, s1 = _along(x, z, math.sin(a), -math.cos(a), b, r)
                    if s0 > s1 or s1 < -aft[i] or s0 > sees:
                        continue
                    depth[i] = max(depth[i], need + .1)
                    gap = max(s0 - fore[i], 0.0)
                    up = need - y
                    if up <= .02 or up < min(.8 * slope[i] * gap, (up + .1) * (1 - math.exp(-.9 * gap))):
                        continue                                         # it will be over it in time
                    if s0 <= 0:                                          # over its foot already, too low: out by the nearest side
                        dx = x - min(max(x, b[0]), b[1])
                        dz = z - min(max(z, b[4]), b[5])
                        if dx * dx + dz * dz < 1e-9:
                            dx, dz = x - .5 * (b[0] + b[1]), z - .5 * (b[4] + b[5])
                        yaw[i] = math.atan2(dx, -dz)
                        turned = True
                        break
                    left, right = 0.0, 0.0                               # how far round the heap's two sides are from the way it goes now
                    for q in range(m):
                        if rocks[q, 6] != b[6]:
                            continue
                        for cx in (rocks[q, 0] - r, rocks[q, 1] + r):
                            for cz in (rocks[q, 4] - r, rocks[q, 5] + r):
                                e = (math.atan2(cx - x, -(cz - z)) - now + math.pi) % (2 * math.pi) - math.pi
                                left, right = min(left, e), max(right, e)
                    want = (yaw[i] - now + math.pi) % (2 * math.pi) - math.pi
                    if left <= want <= right:
                        yaw[i] = now + (left - .05 if -left < right else right + .05)
                        turned = True
                    break
            if not turned:
                break


def heaps(boxes) -> np.ndarray:
    """The tank's rocks ([x0, x1, y0, y1, z0, z1] each, metres) with a seventh number: which heap each is in. Boxes too close together for a fish to go
    between them are one heap."""
    b = np.asarray(boxes, float).reshape(-1, 6)
    heap = np.arange(len(b))
    r = WATER + .05
    for i in range(len(b)):
        for j in range(i):
            if b[i, 0] - r < b[j, 1] + r and b[j, 0] - r < b[i, 1] + r and b[i, 4] - r < b[j, 5] + r and b[j, 4] - r < b[i, 5] + r:
                heap[heap == heap[i]] = heap[j]
    return np.concatenate([b, heap[:, None]], 1)


@njit(cache=True)
def _wish(p, f, speed_, sees, keep, heeds, reach, apart, align, among, far, seen, known, avoid, alarm, level, wide, stray, noise, host, target, pace, way, cruise, K, dt, yaw, depth, speed, bends):
    """Every fish's three wishes from what it has gathered: see School.wants. K: the row's numbers (School.__init__ lays them out). keep: how much a
    fish holds to the way it is going when it is pulled two ways at once (a shark on one side, a wall on the other): without it the wish turns
    right round from one look to the next, and fish that dither run into each other."""
    (cx, cz, ra, rb, sense, w_round, w_align, w_together, w_apart, w_stray, w_level, loose, turn, x0, x1, z0, z1, y0, y1, rise, burst, pull,
     l_lo, l_hi, r_lo, r_hi, tau, company, cohere, catch, order, give, passes, left_out) = K
    n = p.shape[0]
    mx = my = mz = 0.0
    for i in range(n):
        mx, my, mz = mx + p[i, 0] / n, my + p[i, 1] / n, mz + p[i, 2] / n
    k = dt / tau
    lo = np.array([x0, y0, z0])
    hi = np.array([x1, y1, z1])
    room = np.array([turn, .6 * turn, turn])
    w, hold = np.empty(3), np.empty(3)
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
        off = math.sqrt(fx * fx + fy * fy + fz * fz)
        fn = max(off, loose if known[i] > 0 else 1e-6)
        if company > 0 and known[i] > 0:                                 # among its school it does not press for the middle; the further it is left out, the more it wants back
            fn = off / max(min(off / loose - 1, 2.0), 1e-3) if off > 0 else 1.0
        fx, fy, fz = fx / fn, fy / fn, fz / fn
        # those round about it: nothing in the middle of them, where they are on every side; at the school's edge they are all on one, and it closes in
        tight = known[i] / heeds
        gx, gy, gz = among[i, 0] * reach / cohere, among[i, 1] * reach / cohere, among[i, 2] * reach / cohere
        gn = max(math.sqrt(gx * gx + gy * gy + gz * gz), 1.0)
        fx, fy, fz = fx + gx / gn, fy + gy / gn, fz + gz / gn
        # its school behind it is a matter of pace (below), not of turning round
        on = min(fx * f[i, 0] + fy * f[i, 1] + fz * f[i, 2], 0.0) * company * tight
        px, py, pz = fx - on * f[i, 0], fy - on * f[i, 1], fz - on * f[i, 2]
        alone = 1 - company * tight                                      # its own small wanderings it keeps for when it is by itself
        # left out (a big animal drove it off, or it fell behind): with fewer than three of its kind in reach it wants back, `left_out` times as much
        # again when there is none, and hurries; its own round of the tank comes second until it is among them
        lone = max(1 - known[i] / 3, 0.0) if left_out > 0 else 0.0
        back = w_together * (1 + left_out * lone)
        # its kind's way round the tank, on the round it likes just now
        a, b = ra * wide[i], rb * wide[i]
        q = math.atan2((z - cz) / b, (x - cx) / a) + sense * .45
        tx, tz = cx + a * math.cos(q) - x, cz + b * math.sin(q) - z
        tn = max(math.sqrt(tx * tx + tz * tz), 1e-9)
        w[0] = w_round * tx / tn + alone * w_stray * stray[i, 0] * f[i, 2] + w_align * align[i, 0] + back * px
        w[1] = min(max(w_level * (level[i] - y), -.5), .5) + alone * .3 * w_stray * stray[i, 1] + w_align * align[i, 1] + back * py
        w[2] = w_round * tz / tn - alone * w_stray * stray[i, 0] * f[i, 0] + w_align * align[i, 2] + back * pz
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
        own = math.sqrt(w[0] * w[0] + w[1] * w[1] + w[2] * w[2]) / (1 + press)
        near = (w_apart * (1 + press) if passes > 0 else w_apart) * math.sqrt(apart[i, 0] ** 2 + apart[i, 1] ** 2 + apart[i, 2] ** 2)
        mind = w_apart * (1 + press) if passes > 0 else w_apart           # (the more so as it bolts: it turns away from the one beside it, not through it)
        for c in range(3):                                               # but keeping apart from its neighbours always does
            w[c] = w[c] / (1 + press) + avoid[i, c] + mind * apart[i, c]
        asked = own + press + near                                       # how much is asked of it in all, whichever way
        tightest = facing = 0.0
        for c in range(3):                                               # the walls, the sand and the surface: turn along them, the nearer the harder
            soon = sees * speed_[i] * f[i, c] if c != 1 else 0.0           # (it sees a wall it is heading for `sees` seconds before it is there)
            below = min(max(1 - (p[i, c] + min(soon, 0.0) - lo[c]) / room[c], 0.0), 1.5)
            above = min(max(1 - (hi[c] - p[i, c] - max(soon, 0.0)) / room[c], 0.0), 1.5)
            size = math.sqrt(w[0] * w[0] + w[1] * w[1] + w[2] * w[2])
            if below > 0:
                w[c] = max(w[c], 0.0)
            elif above > 0:
                w[c] = min(w[c], 0.0)
            w[c] += size * (below * below - above * above) * 1.5
            asked += size * abs(below * below - above * above) * 1.5
            tightest = max(tightest, 1 - (p[i, c] - lo[c]) / room[c], 1 - (hi[c] - p[i, c]) / room[c])
            if c != 1 and sees > 0 and (soon < 0 and below > 0 or soon > 0 and above > 0):
                facing = max(facing, min(max(below, above), 1.0) * abs(f[i, c]))
            hold[c] = 0.0 if max(below, above) > 1 else max(f[i, c], 0.0) if below > 0 else min(f[i, c], 0.0) if above > 0 else f[i, c]
        if facing > 0:                                                   # and it turns the way its kind goes round the tank, so that they all turn to the same side
            size = 1.5 * facing * math.sqrt(w[0] * w[0] + w[1] * w[1] + w[2] * w[2])
            w[0], w[2] = w[0] + size * tx / tn, w[2] + size * tz / tn
        for c in range(3):                                               # where all that comes to little, one thing against another, it goes on the way it
            w[c] += keep * asked * hold[c]                               # is going: along a wall, but never at one
        size = max(math.sqrt(w[0] * w[0] + w[1] * w[1] + w[2] * w[2]), 1e-9)
        yaw[i] = math.atan2(w[0], -w[2])
        # in company it does not turn far from the way its neighbours go: they turn with it, and a turn runs through the school. Not when a big
        # animal is on it, nor close to a wall
        free = max(1 - tight, min(2 * press, 1.0), alarm[i], min(max(4 * tightest - 3, 0.0), 1.0))
        if order < math.pi and free < 1 and align[i, 0] ** 2 + align[i, 2] ** 2 > .1:
            theirs = math.atan2(align[i, 0], -align[i, 2])
            by, most = (yaw[i] - theirs + math.pi) % (2 * math.pi) - math.pi, order + (math.pi - order) * free
            yaw[i] = theirs + min(max(by, -most), most)
        depth[i] = min(max(y + rise * w[1] / size, y0), y1)
        # pace: catch up with those ahead, wait for those behind, ease off behind one too near; faster when a big animal is close
        on = apart[i, 0] * f[i, 0] + apart[i, 1] * f[i, 1] + apart[i, 2] * f[i, 2]
        most = max(catch, give)
        ahead = min(max(catch * (fx * f[i, 0] + fy * f[i, 1] + fz * f[i, 2]) + give * on, -most), most)      # `give`: how much it gives way in pace to one close ahead (or hurries on from one behind)
        if ahead > 0:                                                    # (left alone it goes as fast as it can keep up, or it never catches a school that swims on)
            ahead *= 1 + max(burst - 1 - most, 0.0) * lone / most
        dash = min(max(alarm[i], 0.0), 1.0)
        if bends:                                                        # startled it bends first and bursts away when it is round, not on into what startled it
            dash *= min(max(1.6 - abs((yaw[i] - math.atan2(f[i, 0], -f[i, 2]) + math.pi) % (2 * math.pi) - math.pi), .0), 1.0)
        speed[i] = cruise[i] * (1 + ahead) * (1 + (burst - 1) * dash)
        if host[i] >= 0:
            behind = min(apart[i, 0] * f[i, 0] + apart[i, 1] * f[i, 1] + apart[i, 2] * f[i, 2], 0.0)      # another fish close ahead: ease off
            speed[i] = min(max(pace[i] + .8 * along + .3 * behind, .5 * cruise[i], cruise[i] * (1 + (burst - 1) * min(alarm[i], 1.0)) * min(alarm[i] * 4, 1.0)),
                           burst * cruise[i])                           # (it does not idle in its host's way)


@njit(cache=True)
def _count(p, f, fore, aft, length, L, n_idx, n_at, n_drift, n_stop, m, age, held, touched, rocks):
    """Where steering failed: a fish past the glass, the walls, the sand, the surface, nearer than `stop` to a big animal's skin, or in a rock. It moves nothing.
    L: glass, the walls' x and z, the sand's and the surface's heights. age: seconds since the outlines were looked at. held: (6, fish) was it so
    last time; touched: how often each began."""
    glass, x0, x1, z0, y0, y1 = L
    n = p.shape[0]
    hit = np.zeros((6, n), np.bool_)
    for i in range(n):
        up = max(fore[i] * f[i, 1], -aft[i] * f[i, 1])
        low = max(-fore[i] * f[i, 1], aft[i] * f[i, 1])
        hit[0, i] = p[i, 2] + max(fore[i] * f[i, 2], -aft[i] * f[i, 2]) > -.5 * glass
        hit[1, i] = p[i, 2] < z0 or p[i, 0] < x0 or p[i, 0] > x1
        hit[2, i] = p[i, 1] - low < y0 + .1 * length[i]
        hit[3, i] = p[i, 1] + up > y1 - .1 * length[i]
    for r in range(m):                                                   # the outlines as last looked at, carried on at their animal's speed
        i = n_idx[r]
        gx, gy, gz = p[i, 0] - n_at[r, 0] - n_drift[r, 0] * age, p[i, 1] - n_at[r, 1] - n_drift[r, 1] * age, p[i, 2] - n_at[r, 2] - n_drift[r, 2] * age
        d = math.sqrt(gx * gx + gy * gy + gz * gz)
        c = -(f[i, 0] * gx + f[i, 1] * gy + f[i, 2] * gz) / max(d, 1e-6)
        if d - max(fore[i] * c, -aft[i] * c, 0.0) < n_stop[r]:
            hit[4, i] = True
    for k in range(rocks.shape[0]):
        b = rocks[k]
        for i in range(n):
            for q in (fore[i], 0.0, -.5 * aft[i], -aft[i]):
                x, y, z = p[i, 0] + q * f[i, 0], p[i, 1] + q * f[i, 1], p[i, 2] + q * f[i, 2]
                if b[0] < x < b[1] and y < b[3] and b[4] < z < b[5]:
                    hit[5, i] = True
    for k in range(6):
        for i in range(n):
            if hit[k, i] and not held[k, i]:
                touched[k] += 1
            held[k, i] = hit[k, i]


@njit(cache=True)
def _press(p, v, f, fore, aft, length, mass, L, stiff, push, per, tail_at):
    """The glass, the sand, the surface and the walls for fish that move only by their bodies: a springy push in newtons on the end of the fish that is
    there (its snout or its tail's tip), as a thing that is really there gives. Nothing else pushes a fish: not its neighbours, not a big animal.
    v: each fish's velocity (its first three columns); stiff: the spring, radians a second. push: (pieces, 3) newtons, written here: each fish's
    first piece is its snout, piece `tail_at` its tail's tip, `per` pieces a fish."""
    glass, x0, x1, z0, y0, y1 = L
    n = p.shape[0]
    k, c = stiff * stiff, 2 * stiff
    head, tail = push[0::per], push[tail_at::per]                        # views: one row a fish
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
        if p[i, 2] < z0:
            head[i, 2] += max(mk * min(z0 - p[i, 2], .1) - mc * v[i, 2], 0.0)
        if p[i, 0] < x0:
            head[i, 0] += max(mk * min(x0 - p[i, 0], .1) - mc * v[i, 0], 0.0)
        elif p[i, 0] > x1:
            head[i, 0] -= max(mk * min(p[i, 0] - x1, .1) + mc * v[i, 0], 0.0)
        nose = -fore[i] * f[i, 1] >= aft[i] * f[i, 1]                    # which end is lower
        past = y0 + .2 * length[i] - (p[i, 1] + (fore[i] * f[i, 1] if nose else -aft[i] * f[i, 1]))
        if past > 0:
            push = max(mk * past - mc * v[i, 1], 0.0)
            if nose:
                head[i, 1] += push
            else:
                tail[i, 1] += push
        past = p[i, 1] + (-aft[i] * f[i, 1] if nose else fore[i] * f[i, 1]) - (y1 - .2 * length[i])
        if past > 0:
            push = -max(mk * past + mc * v[i, 1], 0.0)
            if nose:
                tail[i, 1] += push
            else:
                head[i, 1] += push


@njit(cache=True)
def _clip(v, lo, hi):
    return lo if v < lo else hi if v > hi else v


@njit(cache=True)
def _advance(dt, want_yaw, want_speed, want_depth, alarm, hurry, most, quick, calm, steep, bank, b0, b1, b2, length, fore, L, pos, yaw, pitch, roll, turn, speed, phase, bend, keeps):
    """`advance`, fish by fish, in place. L: as `_count`: a fish that would put its snout through the glass, the sand or the surface goes no further."""
    glass, y0, y1 = L[0], L[4], L[5]
    for i in range(yaw.shape[0]):
        err = _round_to(want_yaw[i] - yaw[i], turn[i] if keeps else 0.0)
        lim = most * (1 + max(alarm[i], hurry[i]))
        turn[i] += (_clip(quick * (1 + hurry[i]) * err, -lim, lim) - turn[i]) * (dt / (.12 - .05 * hurry[i]))
        yaw[i] += turn[i] * dt
        slope = calm + (steep - calm) * _clip(alarm[i], 0.0, 1.0)
        pitch[i] += (_clip(.9 * (want_depth[i] - pos[i, 1]), -slope, slope) - pitch[i]) * (dt / .4)
        roll[i] += (_clip(.18 * turn[i], -bank, bank) - roll[i]) * (dt / .25)
        speed[i] += (want_speed[i] - speed[i]) * (dt / .5)
        phase[i] += (b0[i] + max(speed[i] - b1[i], 0.0) * b2[i]) * dt
        bend[i] += (_clip(1.25 * turn[i] * length[i] / max(speed[i], .1), -1.3, 1.3) - bend[i]) * (dt / .2)
        cp, go = math.cos(pitch[i]), speed[i] * dt
        fx, fy, fz = math.sin(yaw[i]) * cp, math.sin(pitch[i]), -math.cos(yaw[i]) * cp
        if fz > 1e-3:
            go = min(go, max((-glass - fore[i] * fz - pos[i, 2]) / fz, 0.0))
        if fy < -1e-3:
            go = min(go, max((pos[i, 1] + fore[i] * fy - y0 - .2 * length[i]) / -fy, 0.0))
        elif fy > 1e-3:
            go = min(go, max((y1 - .2 * length[i] - pos[i, 1] - fore[i] * fy) / fy, 0.0))
        pos[i, 0] += fx * go
        pos[i, 1] += fy * go
        pos[i, 2] += fz * go


def advance(s: "School", dt: float) -> None:
    """How a fish's place and heading follow what it wants (s.want_yaw, s.want_speed, s.want_depth) when it is NOT on its own body (Bodies):
    plain turning towards the wanted heading, a nose angle from the wanted depth, the speed eased to the wanted one, and straight ahead
    along the nose: never sideways. In: the wants. Out: pos, yaw, pitch, roll, turn, speed, phase, bend. (Compiled: `_advance`; the same in numpy, and the
    test that they agree: aquarium/service/tests/school_plain.py.)"""
    row = s.row
    _advance(dt, s.want_yaw, s.want_speed, s.want_depth, s.alarm, s.hurry, float(row["turn"]), float(row["quick"]), s.calm, s.steep, float(row.get("bank", .12)),
             *s.beat, s.len, s.fore, s._L, s.pos, s.yaw, s.pitch, s.roll, s.turn, s.speed, s.phase, s.bend, bool(row["berth"].get("comes_s")))


@njit(cache=True)
def _steer(dt, vel, fwd, u, length, want_yaw, want_speed, want_depth, alarm, rush, X, most, quick, share, settle, calm, steep, nose, asked, yaw, turn, urgent, speed, climb, keeps, dart):
    """What each fish on its own body asks of that body, from its three wishes (Bodies.step): a turning rate, a speed, a slope. asked: the turn it
    is asking just now, eased towards the wish. yaw: where it is going (out)."""
    for i in range(yaw.shape[0]):
        # it steers by where it is going, not by where its nose points: a bend swings the nose at once, and steering by that would bend it back
        if math.hypot(vel[i, 0], vel[i, 2]) > .1:
            yaw[i] = math.atan2(vel[i, 0], -vel[i, 2])
        else:
            yaw[i] = math.atan2(fwd[i, 0], -fwd[i, 2])
        hurry = _clip(max(alarm[i], rush[i]), 0.0, 1.0)
        lim = most * (share + (1 - share) * hurry) * (1 + alarm[i])
        lim = min(lim, max(u[i], .1) / ((1 - .4 * hurry) * length[i]))   # nor a tighter round than a body swims: a length's radius (startled, 0.6)
        err = _round_to(want_yaw[i] - yaw[i], asked[i] if keeps else 0.0)
        if dart[i] > 0:                                                  # a fast start: bent as far as it goes until it is nearly round, then straight, and it beats away
            asked[i] = _clip(3 * quick * err, -lim, lim)
        else:
            asked[i] += (_clip(quick * (.5 + .5 * hurry) * err, -lim, lim) - asked[i]) * min(dt / (settle * (1 - .7 * hurry)), 1.0)
        turn[i], urgent[i], speed[i] = asked[i], hurry, want_speed[i]
        slope = calm + (steep - calm) * _clip(alarm[i], 0.0, 1.0)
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
    speed to beat for, a slope to hold (`_steer`). Where the fish then is, is the water's answer (`_felt`). Only the glass, the
    sand, the surface and the walls push it (`_press`). Every loop is compiled and made ready here, before the first step; the same in numpy:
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
        self.spine = JS.body(self.p, slice(0, n * per), n, s.len, swing=float(s.row.get("drawn_swing", 1.0)) / JS.DRAWN_SWING, **({"drag": float(s.row["drag"])} if "drag" in s.row else {}))
        self.spine.phase[:] = s.phase
        self.spine.shape()
        self.swim = W.Swim(self.p, s.pos, np.stack([turn(y, 0.0, 0.0) for y in s.yaw]), righting=self.spine.mass * W.G * JS.METACENTRE * s.len)
        self.swim.start(s.fwd() * s.speed[:, None])
        self.motor = JS.Motor(self.spine, s.beat[0] + np.maximum(s.cruise - s.beat[1], 0) * s.beat[2], s.cruise)
        self.motor.calm = float(s.row.get("calm_sweep", 1.0))
        self.motor.brake = float(s.row.get("brake", 0.0))
        self.motor.easing, self.motor.bank = float(s.row.get("bend_ease", 0.0)), float(s.row.get("bank", 0.0))
        self.lies, self.rolls = (float(v) for v in s.row.get("sway", (0.0, 0.0)))      # radians: how far from upright each lies for good, and how much it rolls about that
        if self.lies or self.rolls:
            self.rng = np.random.default_rng([n, int(1e6 * s.len[0]), 7])
            self.set, self.roll = self.rng.normal(0, self.lies, n), np.zeros(n)
        self.who, self.per, self.tail_at = np.arange(n), per, len(JS.STATIONS) - 1
        self.push = np.zeros((n * per, 3))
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
        _steer(1 / 60, m.vel, m.fwd, m.u, s.len, s.want_yaw, s.want_speed, s.want_depth, s.alarm, s.hurry, sw.X, float(s.row["turn"]), float(s.row["quick"]), self.CALM, self.SETTLE,
               s.calm, s.steep, m.pitch, c(z), c(z), c(z), c(z), c(z), c(z), False, z)
        _press(sw.X, sw.xi, m.fwd, s.fore, s.aft, s.len, self.spine.mass, s._L, self.STIFF, c(self.push), self.per, self.tail_at)
        _felt(sw.R, m.pitch, m.roll, m.yawing, m.u, self.spine.amp, c(z), c(z), c(z), c(z), c(z), np.zeros((3, n)))

    def step(self, s: "School", dt: float) -> None:
        m, sw, row = self.motor, self.swim, s.row
        m.sense(sw, self.who, dt)
        _steer(dt, m.vel, m.fwd, m.u, s.len, s.want_yaw, s.want_speed, s.want_depth, s.alarm, s.hurry, sw.X, float(row["turn"]), float(row["quick"]), self.CALM, self.SETTLE,
               s.calm, s.steep, m.pitch, self.turn, s.yaw, m.turn, m.urgent, m.speed, m.climb, bool(row["berth"].get("comes_s")), s.dart)
        if self.lies or self.rolls:                                      # (a second and a bit from one side to the other, no two alike)
            self.roll += -self.roll * dt / .7 + self.rolls * np.sqrt(2 * dt / .7) * self.rng.standard_normal(s.n)
            m.sway[:] = self.set + self.roll
        m.act(dt)
        _press(sw.X, sw.xi, m.fwd, s.fore, s.aft, s.len, self.spine.mass, s._L, self.STIFF, self.push, self.per, self.tail_at)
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
        # `_ahead`: seconds ahead (a small fish answers sooner and needs less: 5.5 s for each metre of its length, 1 to 3), and body widths of water it wants there
        self.look_out = float(row.get("ahead_s", min(max(5.5 * float(self.len.mean()), 1.0), 3.0))), float(row.get("clear", 2.5))
        self.keep = float(row.get("keep", .6))                           # `_wish`: how much it holds to its way when it is pulled two ways at once
        self.calm, self.steep = float(min(row.get("pitch_calm", .26), row["pitch"])), float(row["pitch"])       # the slope it will take, unhurried and startled
        self.placed = 0                                                 # whether its fish have been put clear of the big animals (`_place`)
        self.look, self.others = 1, []                                  # which step of THINK it looks on, and the other schools it keeps clear of (`meet`)
        self.fore, self.aft = pivot() * self.len, (1 - pivot()) * self.len       # from its origin to the snout and to the tail's tip
        thick = row.get("body", (.12, .25))                             # its width and its depth as shares of its length (the trevally's: mesh and trace)
        self.wide_m, self.deep_m = thick[0] * self.len, thick[1] * self.len
        self.floor, self.surface = tank["floor"], tank["surface"]
        self.rocks = heaps(tank.get("rocks") or [])                      # what stands on the sand: boxes (the scene file's `rocks`)
        self.near_rocks = self.rocks[:0]                                 # those near the school at the last look
        self.w = row["weights"]
        self.k = min(row["neighbours"], n - 1)
        self.apart, self.reach, self.see2 = row["apart"] * self.len, row["reach"], row["see"] ** 2
        self.cruise = rng.uniform(*row["speed"], n)                     # each one's own easy pace, for life
        self.hard, self.lead = float(row["berth"]["touch"]), float(row["berth"]["lead_s"])       # `lead_s`: it also keeps clear of where a big animal will be then
        self.stop = float(row["berth"]["stop"])                         # `touch`: where the push away is full; `stop`: nearer than this is counted as a failure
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
                            row["burst"], pl.get("pull", 0.0), *row["level"], *row["ring_scale"], row["tau_s"],
                            row.get("company", 0.0), row.get("cohere_m", row["reach"]), row.get("catch_up", .3), row.get("order", 9.0), row.get("give", .15), row.get("pass_on", 0.0), row.get("left_out", 0.0)], float)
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
        for box in self.rocks:                                           # nor in a rock
            on = (np.abs(self.pos[:, 0] - .5 * (box[0] + box[1])) < .5 * (box[1] - box[0]) + 1.5) & (np.abs(self.pos[:, 2] - .5 * (box[4] + box[5])) < .5 * (box[5] - box[4]) + 1.5)
            self.pos[on, 1] = np.maximum(self.pos[on, 1], box[3] + WATER + .15)
        self.yaw = np.arctan2(-row["sense"] * a * np.sin(q), -row["sense"] * b * np.cos(q)) + rng.normal(0, .2, n)
        self.pitch, self.roll, self.turn, self.bend = (np.zeros(n) for _ in range(4))
        self.speed, self.phase = self.cruise.copy(), rng.uniform(0, 1, n)
        self.level = rng.uniform(*row["level"], n)                      # the height it likes just now
        self.wide = rng.uniform(*row["ring_scale"], n)                  # and how wide a round
        c = float(row.get("company", 0.0))
        self.level += c * (self.level[0] - self.level)                   # a school's fish like much the same (`_moods`)
        self.wide += c * (self.wide[0] - self.wide)
        self.stray = np.zeros((n, 2))                                    # its own small wanderings of heading and height
        self.want_yaw, self.want_depth, self.want_speed = self.yaw.copy(), self.pos[:, 1].copy(), self.cruise.copy()
        self.wish = self.yaw.copy(), self.pos[:, 1].copy(), self.cruise.copy()       # ... and what it would do had it the water to itself (`_wish`)
        self.at_it, self.its_way, self.out_of_it, self.water = np.zeros((n, 3)), np.zeros((n, 3)), np.zeros((n, 3)), np.full(n, 9.0)      # skin that comes near (`_comes`)
        self.dart, self.rest, self.dart_yaw, self.dart_slope = np.zeros(n), np.zeros(n), np.zeros(n), np.zeros(n)      # a fast start: `_dart`
        self.darts = 0
        self.held = np.zeros((n, 3))                                     # the way each was last driven, as a unit vector (0: it is not)
        self._was = {}                                                   # each big animal as it was at the last look: `_moving`
        self.avoid, self.shies, self.alarm = np.zeros((n, 3)), np.zeros((n, 3)), np.zeros(n)
        self._line, self._flee = np.zeros(n, np.int64), np.zeros((n, 3))  # room for `_bolt` to work in
        self.host = np.full(n, -1)                                       # the big animal a pilot is keeping station by
        p = row.get("pilot")
        self.pilot = (self.variant == p["variant"]) if p else np.zeros(n, bool)
        self.until = rng.uniform(0, p["stay_s"][1], n) if p else np.zeros(n)
        self.side = rng.uniform(-1, 1, (n, 2))                           # where by the head, each its own
        self.target, self.pace = self.pos.copy(), self.cruise.copy()     # a pilot's place by its host, and the host's speed
        self.way = np.zeros((n, 3))                                      # ... and the way the host is heading
        self.t = 0.0
        self._touched, self._held = np.zeros(6, np.int64), np.zeros((6, n), bool)        # times a fish began to be where it should not
        self._o = [np.zeros((n, 3)) for _ in range(4)] + [np.zeros(n, np.int64), np.zeros(n, np.int64)]
        most = n * max(len(names), 1)                                    # for `_count`: each fish near a big animal at the last look
        self._near, self._m = _noted(most), 0
        self._least = np.full((max(len(names), 1), 1), 9.0)             # each big animal's nearest fish at the last look, skin to fish
        # the wire's amp is a share of the mesh's drawn tail travel. Moved along its path a fish shows the measured sweep at every speed (the beat's
        # rate is what changes): 1 on the travel first drawn, less on a mesh drawn wider (the row's `drawn_swing`). On its own body: Bodies
        self.amp, self.att = np.full(n, 1.0 / float(row.get("drawn_swing", 1.0))), None
        self._cover = {}                                                 # big animal -> how far its skin is from the nearest of its rough points
        self._spare = np.full(1, 9.0)
        self.chose, self.hurry, self.looked = np.stack([self.yaw, np.zeros(n), np.ones(n)], 1), np.zeros(n), 0.0      # `_ahead`: the heading, slope and pace it last chose, and how much of a flick it is; when it last looked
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
        _flock(self.pos, f, self.apart, float(self.reach), float(self.see2), self.k, *[c(o) for o in self._o], float(self.row.get("gap", 0.0)), self.fore, self.aft, self.wide_m, self.speed, float(self.row.get("foresee_s", 0.0)))
        _berth(self.pos, f, self.fore, self.aft, self.pos, self.pos, 0.0, np.zeros(3), np.zeros(3), 0.0, self.host, 0, 1.0, self.hard, 1.0, 0.0, self.lead, self.stop, c(z3), np.zeros(n),
               *[c(o) for o in self._near], 0, np.ones(1), float(self.row["berth"].get("dread_s", 0.0)), self.held, f, -1.0, 1.0, float(self.row["berth"].get("aside_m", 0.0)))
        _wish(self.pos, f, self.speed, float(self.row.get("wall_s", 0.0)), self.keep, float(max(self.k, 1)), float(self.reach), z3, z3, z3, z3, np.zeros(n, np.int64), np.zeros(n, np.int64), z3, np.zeros(n), c(self.level), c(self.wide), c(self.stray),
              np.zeros((n, 4)), self.host, self.target, self.pace, self.way, self.cruise, self._K, .05, c(z), c(z), c(z), False)
        _count(self.pos, f, self.fore, self.aft, self.len, self._L, *self._near, 0, 0.0, np.zeros((6, n), bool), np.zeros(6, np.int64), self.rocks)
        _ahead(*self._bodies(f), n, 0, *self.look_out, float(self.row["turn"]), float(self.row["quick"]), self.slope(), float(self.row["burst"]), self.cruise, float(self._K[17]), float(self._K[18]), self._L, c(z), c(z), c(self.speed), c(self.chose), c(z), c(z), c(z), c(z), self.rocks, float(self.row.get("headway", 0.0)), self._rate(), float(self.row.get("slowest", .3)), self.at_it, self.its_way, self.out_of_it, self.water, self._turning())
        _bolt(self.pos, self.apart, c(z3), c(z), .7, self._line, self._flee)
        _with_them(self.pos, c(z3), 1.2, 0.0, self._flee)
        _dart(self.pos, f, self.speed, self.fore, self.aft, self.wide_m, self.pos, c(z3), np.zeros(3), 0.0, self.host == 0, 1.8, self.cruise, self.slope(), 1.4, .2, .8, c(z), c(z), c(z), c(z), self.yaw, self._L)
        _comes(self.pos, f, f, self.fore, self.aft, self.pos, c(z3), np.zeros(3), 0.0, self.host == 0, .8, .3, 1.0, .6, c(z3), c(z), c(z3), c(z3), c(z3), c(z), self.held)
        _round(c(self.pos), f, self.fore, self.aft, self.wide_m, self.deep_m, self.slope(), self.rocks, c(z), c(z), c(z))
        _advance(1 / 60, self.want_yaw, self.want_speed, self.want_depth, self.alarm, self.hurry, float(self.row["turn"]), float(self.row["quick"]), self.calm, self.steep,
                 float(self.row.get("bank", .12)), *self.beat, self.len, self.fore, self._L, c(self.pos), c(z), c(z), c(z), c(z), c(self.speed), c(z), c(z), False)
        _record(self.pos, z, z, z, z, z, z, *(np.zeros(n, P.REC)[f] for f in ("p", "q", "phase", "amp", "bend")))

    @property
    def touched(self) -> dict:
        return dict(zip(("glass", "walls", "sand", "surface", "outline", "rock"), (int(v) for v in self._touched)))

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
        """Every rule a fish has, as three wishes (`wish`: heading, the height it would be at, m/s); `look_ahead` then finds the water for them. dt: since
        the last look. Nothing here moves a fish or knows how one moves."""
        self._animals(animals, dt)
        p, f = self.pos, self.fwd()
        apart, align, among, far, seen, known = self._o
        _flock(p, f, self.apart, float(self.reach), float(self.see2), self.k, apart, align, among, far, seen, known, float(self.row.get("gap", 0.0)), self.fore, self.aft, self.wide_m, self.speed, float(self.row.get("foresee_s", 0.0)))
        need = float(self.row["berth"].get("aside_m", 0.0))
        if need > 0:                                                     # it does not press up against the surface, nor down into the sand
            up = self.avoid[:, 1]
            room = np.where(up > 0, float(self._K[18]) - p[:, 1], p[:, 1] - float(self._K[17]))
            self.avoid[:, 1] = up * np.clip(room / need, 0.0, 1.0)
        if self.row["berth"].get("comes_s"):
            size = np.linalg.norm(self.avoid, axis=1)
            self.held[:] = np.where((size > .5)[:, None], self.avoid / np.maximum(size, 1e-9)[:, None], 0.0)
        steady = float(self.row["berth"].get("steady_s", 0.0))
        if steady > 0:                                                   # it goes by what it has seen of an animal over a moment, not by the last look alone
            self.shies += (self.avoid - self.shies) * min(dt / steady, 1.0)
            self.avoid[:] = self.shies
        share = float(self.row.get("with_them", 0.0))
        if share > 0 and np.abs(self.avoid).max() > .1:
            _with_them(p, self.avoid, 1.2, share, self._flee)
        share = float(self.row.get("pass_on", 0.0))
        if share > 0 and self.alarm.max() * share > .2:
            _bolt(p, self.apart, self.avoid, self.alarm, share, self._line, self._flee)
        _wish(p, f, self.speed, float(self.row.get("wall_s", 0.0)), self.keep, float(max(self.k, 1)), float(self.reach), apart, align, among, far, seen, known, self.avoid, self.alarm, self.level, self.wide, self.stray, self._moods(),
              self.host, self.target, self.pace, self.way, self.cruise, self._K, dt, *self.wish, bool(self.row["berth"].get("comes_s")) and not (getattr(self, "body", None) is not None and self.row["berth"].get("dart")))     # (a body turns the slower the slower it goes: it bursts at once)
        self.near_rocks = self._rocks_near()
        if len(self.near_rocks):
            _round(p, f, self.fore, self.aft, self.wide_m, self.deep_m, self.slope(), self.near_rocks, *self.wish)

    def _rocks_near(self) -> np.ndarray:
        """The rocks that any of its fish may come to within the next SEES seconds: none, most of the time, for a school that is well above them."""
        if not len(self.rocks):
            return self.rocks
        far = SEES * float(self.speed.max()) + 1.5
        lo, hi = self.pos.min(0) - far, self.pos.max(0) + far
        b = self.rocks
        low = min(float(self.pos[:, 1].min()), float(self.wish[1].min())) - WATER - .4
        return b[(b[:, 0] < hi[0]) & (b[:, 1] > lo[0]) & (b[:, 4] < hi[2]) & (b[:, 5] > lo[2]) & (b[:, 3] > low)]

    def _moods(self) -> np.ndarray:
        """The chances that move what each fish likes (its height, how wide a round) and its small wanderings, (fish, 4). A school's fish like
        much the same: it is the same water and the same light for all of them, so the row's `company` share of the first two is common to all."""
        own = self.rng.normal(0, 1, (self.n, 4))
        c = float(self._K[27])
        if c > 0:
            own[:, :2] = np.sqrt(c) * self.rng.normal(0, 1, 2) + np.sqrt(1 - c) * own[:, :2]
        return own

    def look_ahead(self, part: int) -> None:
        """A third of its fish turn their wishes into what they will do, clear of where the others will be (`_ahead`): want_yaw, want_depth, want_speed."""
        _ahead(*self._bodies(self.fwd()), self.n, part, *self.look_out, float(self.row["turn"]), float(self.row["quick"]), self.slope(), float(self.row["burst"]),
               self.cruise, float(self._K[17]), float(self._K[18]), self._L, *self.wish, self.chose, self.want_yaw, self.want_depth, self.want_speed, self.hurry, self.near_rocks, float(self.row.get("headway", 0.0)), self._rate(), float(self.row.get("slowest", .3)), self.at_it, self.its_way, self.out_of_it, self.water, self._turning())
        go = self.dart > 0
        if go.any():                                                     # a fast start is not steered: the way it chose, at a burst
            self.want_yaw[go], self.want_speed[go], self.hurry[go], self.alarm[go] = self.dart_yaw[go], self.cruise[go] * float(self.row["burst"]), 1.0, 1.0
            self.want_depth[go] = self.pos[go, 1] + self.dart_slope[go] / .9
            self.chose[go, 0], self.chose[go, 1], self.chose[go, 2] = self.dart_yaw[go], self.dart_slope[go], 1.0

    def _turning(self) -> np.ndarray:
        """How fast each is turning, for a fish that keeps to the turn it has begun (0: it does not: a row without `berth.comes_s`)."""
        return self.turn if self.row["berth"].get("comes_s") else np.zeros(self.n)

    def _rate(self) -> np.ndarray:
        """How fast each fish's body can turn just now, rad/s, as `_steer` asks it to (0: it is moved along its path, or the row's `knows_body` is off)."""
        if getattr(self, "body", None) is None or not self.row.get("knows_body"):
            return np.zeros(self.n)
        h, most = np.clip(np.maximum(self.alarm, self.hurry), 0, 1), float(self.row["turn"])
        return (1 - min(float(self.row.get("bend_ease", 0.0)), .3)) * np.minimum(most * (Bodies.CALM + (1 - Bodies.CALM) * h) * (1 + self.alarm), np.maximum(self.speed, .1) / ((1 - .4 * h) * self.len))

    def _soon(self) -> np.ndarray:
        """The way each will be heading once the turn it is in is done: a fish turning at w has w / quick still to go."""
        cp, more = np.cos(self.pitch), self.turn / float(self.row["quick"])
        ease = float(self.row.get("bend_ease", 0.0))
        if ease and getattr(self, "body", None) is not None:             # (a body that is bent will turn: what is still to come of a turn can be read off it)
            more = .5 * (self.turn + self.body.motor.gain * self.bend * np.maximum(self.speed, .1) / self.len) * (1 / float(self.row["quick"]) + ease)
        yaw = self.yaw + more
        return np.stack([np.sin(yaw) * cp, np.sin(self.pitch), -np.cos(yaw) * cp], 1)

    def _bodies(self, f: np.ndarray) -> tuple:
        """This school's fish and then those of the other schools it keeps clear of: where, which way, how fast, and their sizes, for `_ahead`."""
        mine = (self.pos, f, self.speed, self.fore, self.aft, self.wide_m, self.deep_m, self._soon())
        if not self.others:
            return mine
        return tuple(np.concatenate(q) for q in zip(mine, *((o.pos, o.fwd(), o.speed, o.fore, o.aft, o.wide_m, o.deep_m, o._soon()) for o, _, _ in self.others)))

    def _animals(self, animals: list, dt: float) -> None:
        """Part of `wants`: the berth from each big animal's true outline and from where it will be (`avoid`, `alarm`); the pilots choose,
        keep and leave their hosts (`target`, `pace`, `way`); and the berth from the other schools' fish (`_others`)."""
        p, row = self.pos, self.row
        self.avoid[:], self.water[:] = 0.0, 9.0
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
                                 self.avoid, self.alarm, *self._near, self._m, self._spare, float(self.row["berth"].get("dread_s", 0.0)), self.held, self.fwd(), float(self._K[17]), float(self._K[18]), float(self.row["berth"].get("aside_m", 0.0)))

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
                             float(self.w["berth"]), float(self.fear[j]), self.lead, self.stop, self.avoid, self.alarm, *self._near, self._m, self._least[j], float(self.row["berth"].get("dread_s", 0.0)), self.held, self.fwd(), float(self._K[17]), float(self._K[18]), float(self.row["berth"].get("aside_m", 0.0)))
            soon = float(row["berth"].get("comes_s", 0.0))
            if soon > 0:
                H, V = self._moving(j, a, H)
                _comes(p, f, self.fwd(), self.fore, self.aft, H, V, a.pos, reach * reach, self.host == j, self.hard + .5, self.hard, float(self.w["berth"]), soon, self.avoid, self.alarm,
                       self.at_it, self.its_way, self.out_of_it, self.water, self.held)
                near = float(row["berth"].get("dart", 0.0))
                if near > 0:
                    was = self.dart > 0
                    _dart(p, self.fwd(), self.speed, self.fore, self.aft, self.wide_m, H, V, a.pos, reach * reach, self.host == j, float(row["burst"]), self.cruise, self.slope(), 1.4, near, .8,
                          self.dart, self.rest, self.dart_yaw, self.dart_slope, self.yaw, self._L)
                    self.darts += int(((self.dart > 0) & ~was).sum())

    def _moving(self, j: int, a, H: np.ndarray) -> tuple:
        """A big animal's skin where it is now and how each place on it moves: as its body goes and turns, and as its shape changes (its beat), which the
        world gives afresh only a few times a second; between those the shape goes on as it was changing."""
        L = (H - a.pos) @ a.A
        t0, L0, p0, A0, since, beat = self._was.get(j, (-9.0, L, a.pos, a.A, self.t, None))
        dt = self.t - t0
        if dt > .2 or beat is None:                                      # it was not near a moment ago: only the way it goes is known yet
            beat, since, V = np.zeros_like(L), self.t, np.broadcast_to(-a.A[:, 2] * a.speed, H.shape).copy()
        else:
            if np.abs(L - L0).max() > 1e-6:
                beat, since = (L - L0) / max(self.t - since, 1e-3), self.t
            V = (a.pos - p0) / dt + L @ (a.A - A0).T / dt + beat @ a.A.T
            H = H + beat @ a.A.T * min(self.t - since, .2)
        self._was[j] = self.t, L, a.pos.copy(), a.A.copy(), since, beat
        return np.ascontiguousarray(H), np.ascontiguousarray(V)


    # ------------------------------------------------------------------------------------------------ where steering failed

    def count(self) -> None:
        """What steering did not prevent, counted in `touched` each time it begins (`_count`). Nothing is moved by it."""
        _count(self.pos, self.fwd(), self.fore, self.aft, self.len, self._L, *self._near, self._m, self.t - self.looked, self._held, self._touched, self.near_rocks)

    def step(self, dt: float, animals: list = (), tick: int = 0, skin=None) -> None:
        """skin(j): places on big animal j's skin where they are now (World._skin, which keeps each one's shape); without it each is asked."""
        self.t += dt
        self.skin = skin or (lambda j: animals[j].hull()[:, :3])
        self._walls()
        if self.placed < 1 and animals:
            self._place(animals)
        if self.dart.any() or self.rest.any():
            over = (self.dart > 0) & (self.dart <= dt)
            self.dart[:], self.rest[:] = np.maximum(self.dart - dt, 0.0), np.maximum(self.rest - dt, 0.0)
            self.rest[over] = .1
        if tick % THINK == self.look:
            self.wants(animals, THINK * dt)
            self.looked = self.t
        self.look_ahead((tick - self.look) % THINK)
        if self.body is not None:
            self.body.step(self, dt)
        else:
            advance(self, dt)
        if tick % THINK == (self.look + 1) % THINK:
            self.count()

    def _place(self, animals: list) -> None:
        """Once, before the first step and so before anybody has seen them: a fish dealt a place within START of a big animal's outline is dealt
        another, clear of the animals, the rocks, its own kind and the other schools. (A school is placed knowing only where the animals' middles are.)"""
        self.placed = 1
        skins = [np.ascontiguousarray(self.skin(j), float) for j in range(len(animals))]
        body = lambda p, i: p + self.fwd()[i] * (self.fore[i] - np.linspace(0, 1, 5)[:, None] * self.len[i])      # noqa: E731
        gap = lambda p, i: min(_nearest(q, H, 1)[0] for q in body(p, i) for H in skins)      # noqa: E731
        k = self._K
        lo, hi = np.array([k[13], k[17] + .1, k[15]]), np.array([k[14], k[18] - .1, k[16]])
        mid = self.pos.mean(0)
        for i in range(self.n):
            if gap(self.pos[i], i) >= START:
                continue
            best, most = self.pos[i].copy(), -1.0
            for wide in (1.0, 1.0, 1.0, 1.5, 1.5, 2.0, 2.0, 3.0):        # a wider throw each time it finds nothing
                for p in np.clip(mid + self.rng.normal(0, 1, (8, 3)) * (1.6 * wide, .45, 1.6 * wide), lo, hi):
                    for box in self.rocks:
                        if abs(p[0] - .5 * (box[0] + box[1])) < .5 * (box[1] - box[0]) + 1.5 and abs(p[2] - .5 * (box[4] + box[5])) < .5 * (box[5] - box[4]) + 1.5:
                            p[1] = max(p[1], box[3] + WATER + .15)
                    kin = np.linalg.norm(self.pos - p, axis=1)
                    kin[i] = 9.0
                    room = min(gap(p, i) / START, kin.min() / self.len[i], *(np.linalg.norm(o.pos - p, axis=1).min() / (.5 * (o.len.max() + self.len[i]) + .1) for o, _, _ in self.others), 1.0)
                    if room > most:
                        best, most = p.copy(), room
                if most >= 1.0:
                    break
            self.pos[i] = best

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
