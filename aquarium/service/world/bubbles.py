"""Air in the water: what a diving bird drags under and what its coat leaks, a breath, a filter's stream, one bubble from a fish.
How a scene uses it, its numbers and what it sends: aquarium/handover/platform/bubbles.md. Metres, seconds, y up; millilitres of air; millimetres of bubble.

Air is given to the water at a place, or by a whole body as it goes by (`_ride`). The world remembers it as a line of points in the order they were given (a trail): where each is, how wide,
how old, how many bubbles belong to the stretch to the next one. Three things move a point, and nothing else does:
- the scene's own water;
- the eddies a passing body leaves. Each is a round puff of water pushed sideways, with the water it displaces coming back round it (`_eddies`): it
  has the push the body gave it, takes water in, so grows and slows, and dies. They bend a straight trail into the zigzag and the billows of the films;
- the water the body dragged along and the lift of the air itself: a dense cloud rises together, slower as it takes in water.
Single bubbles are the shader's (Shaders/bubbles.hlsl): it scatters them round the points, each rising through the cloud at the speed of its own size.

The films (penguins going in, 0:26 to 1:10 of https://www.youtube.com/watch?v=snAvGxz7D04; gannets, 1:02 to 1:26 of ...v=1Cp1n_vPvYY): a trail is
straight and dense for a body length, kinks within two, is three or four times as wide and coming apart after four seconds, and a pale cloud after that.
"""
from __future__ import annotations

import math

import numba
import numpy as np

DEFAULT = {
    "rows": 16, "first_row": 0, "width": 256, "points": 128, "gap_m": .06, "life_s": 9.0,
    "coat_ml": 750.0, "rub": .17, "squeeze": 1.0, "refill_s": 25.0, "entry": .09,
    # the coat leaks all over the body, and what is let go slides back along it: tail (from the body's middle), up (the middle of the air round it), its width
    # (1.6 of it is its edge: a little outside the feathers), how freely it leaks there. Body lengths. From the neck to the tail; [] for an animal that leaks only in places
    "body": [[-.30, .005, .050, .4], [-.15, -.003, .088, 1.1], [.05, -.006, .099, 1.1], [.25, .002, .086, 1.0], [.38, .016, .054, 1.4], [.47, .024, .037, 1.0]],
    # and a few places give a stream of their own: right (left for every other animal), up, tail, share of the air, size of its bubbles against radius_mm, width
    "at": [[.17, .01, -.13, .08, 1.8, .014]],
    "radius_mm": .85, "kick": .60, "kink": .75, "girth": .26,
}
SPREAD = .55                    # of the logarithm of a bubble's radius, within a trail; the shader has the same number (bubbles.hlsl)
MEAN = math.exp(4.5 * SPREAD ** 2)               # the mean volume against the volume of the middling bubble
DRAG = .14                      # the share of its own speed that a body leaves in the water right behind it
STIR = .06                      # and how fast that water churns, against its speed
GROW = .42                      # a churning cloud widens at this share of the churning's speed
TAKE = .17                      # a cloud moving through the water widens at this share of its speed (a buoyant puff: .25 of its whole radius)
EDDY = .15                      # an eddy's size as it is shed, body lengths
EDDY_GROW = .16                 # it widens at this share of its own speed
EDDY_LIFE = 4.5                 # seconds
HOLD = 1.3                      # seconds that the turning water behind a body of .65 m keeps its bubbles together before they rise out of it
G = 9.81

AGE_UNIT = 50.0                 # what is sent: age x 50, radius x 100 (so that all of a row's numbers are of one size)
RADIUS_UNIT = 100.0


def volume_ml(radius_mm):
    """The mean bubble's air in a trail whose middling bubble has this radius."""
    return 4 / 3 * math.pi * np.asarray(radius_mm, float) ** 3 * MEAN * 1e-3


fast = numba.njit(cache=True, error_model="numpy", fastmath={"contract", "afn", "arcp", "nsz", "reassoc"})


@numba.njit(error_model="numpy", inline="always")
def _rand(rng):
    """0..1, from a little counter of our own: the same seed, the same trails."""
    x = rng[0]
    x ^= (x << np.uint64(13))
    x ^= (x >> np.uint64(7))
    x ^= (x << np.uint64(17))
    rng[0] = x
    return float(x >> np.uint64(11)) * (1.0 / 9007199254740992.0)


@fast
def _shed(X, V, dt, L, kick, kink, left, side, E, at, rng):
    """Each swimming body leaves a sideways puff of water every `kink` body lengths, now to one side and now to the other of a plane that wanders."""
    for i in range(len(X)):
        u = math.sqrt(V[i, 0] ** 2 + V[i, 1] ** 2 + V[i, 2] ** 2)
        if u < .15 * L[i] / .65:
            continue
        left[i] -= u * dt
        if left[i] > 0:
            continue
        left[i] = kink * L[i] * (.65 + .7 * _rand(rng))
        side[i, 0] = -side[i, 0]
        side[i, 1] += 1.7 * (_rand(rng) - .5)
        fx, fy, fz = V[i, 0] / u, V[i, 1] / u, V[i, 2] / u
        ax, ay, az = (0.0, 1.0, 0.0) if abs(fy) < .8 else (1.0, 0.0, 0.0)
        ex, ey, ez = fy * az - fz * ay, fz * ax - fx * az, fx * ay - fy * ax
        s = 1 / math.sqrt(ex * ex + ey * ey + ez * ez)
        ex, ey, ez = ex * s, ey * s, ez * s
        nx, ny, nz = ey * fz - ez * fy, ez * fx - ex * fz, ex * fy - ey * fx
        c, s = side[i, 0] * math.cos(side[i, 1]), side[i, 0] * math.sin(side[i, 1])
        a = .5 * (_rand(rng) - .3)                                 # a little along the way it went, too
        size = EDDY * L[i] * (.8 + .5 * _rand(rng))
        push = 2 * math.pi * size ** 3 * kick * u * (.6 + .8 * _rand(rng))
        e = E[at[0]]
        at[0] = (at[0] + 1) % len(E)
        e[0], e[1], e[2] = X[i, 0] - fx * .45 * L[i], X[i, 1] - fy * .45 * L[i], X[i, 2] - fz * .45 * L[i]
        e[3], e[4], e[5] = push * (c * ex + s * nx + a * fx), push * (c * ey + s * ny + a * fy), push * (c * ez + s * nz + a * fz)
        e[6], e[7] = size, 1e-6


@fast
def _swirl(x, y, z, E, near, n):
    """The water's velocity from the eddies: each a push I spread over a ball of size c, and the return flow round it; no water piles up anywhere."""
    u = v = w = 0.0
    for j in range(n):
        e = near[j]
        rx, ry, rz = x - e[0], y - e[1], z - e[2]
        r2, c2 = rx * rx + ry * ry + rz * rz, e[6] * e[6]
        if r2 > 16 * c2:
            continue
        q = 1 / (r2 + c2)
        k = q * q * math.sqrt(q) * (1 / (4 * math.pi)) * e[7] * (1 - r2 / (16 * c2))
        a, b = (2 * c2 - r2) * k, 3 * (e[3] * rx + e[4] * ry + e[5] * rz) * k
        u += a * e[3] + b * rx
        v += a * e[4] + b * ry
        w += a * e[5] + b * rz
    return u, v, w


@fast
def _eddies(E, dt, surface):
    """They go along with one another and with their own push, take in water, slow and die."""
    live = np.empty((len(E), 8))
    n = 0
    for e in E:
        if e[7] > 0:
            f = 1 - e[7] / EDDY_LIFE
            live[n] = e
            live[n, 7] = f * min(e[7] / .08, 1.0)
            n += 1
    for e in E:
        if e[7] <= 0:
            continue
        e[7] += dt
        if e[7] >= EDDY_LIFE:
            e[7] = 0.0
            continue
        u, v, w = _swirl(e[0], e[1], e[2], E, live, n)
        e[0] += .5 * u * dt
        e[1] = min(e[1] + .5 * v * dt, surface - .4 * e[6])
        e[2] += .5 * w * dt
        push = math.sqrt(e[3] ** 2 + e[4] ** 2 + e[5] ** 2)
        e[6] += EDDY_GROW * push / (2 * math.pi * e[6] ** 3) * dt
    return live[:n]


@fast
def _drift(rows, turn, P, live, out, alive):
    """Every other tick for each trail: the eddies' water at its points."""
    near = np.empty((max(len(live), 1), 8))
    for k in rows:
        if (k + turn) % 2:
            continue
        lo0 = lo1 = lo2 = 1e9
        hi0 = hi1 = hi2 = -1e9
        for s in range(P.shape[1]):
            if alive[k, s]:
                p = P[k, s]
                lo0, lo1, lo2, hi0, hi1, hi2 = min(lo0, p[0]), min(lo1, p[1]), min(lo2, p[2]), max(hi0, p[0]), max(hi1, p[1]), max(hi2, p[2])
        n = 0
        for e in live:
            c = 4 * e[6]
            if lo0 - c < e[0] < hi0 + c and lo1 - c < e[1] < hi1 + c and lo2 - c < e[2] < hi2 + c:
                near[n] = e
                n += 1
        for s in range(P.shape[1]):
            if alive[k, s]:
                out[k, s, 0], out[k, s, 1], out[k, s, 2] = _swirl(P[k, s, 0], P[k, s, 1], P[k, s, 2], live, near, n)


@fast
def _ride(k, dt, X, R, V, l, body, n, dragged, crossing, size, churn, P, own, stir, wide, amount, radius, on, head):
    """A trail laid down at a swimming body's neck lies still in the water while the body goes on through it, and takes up what each part of the body lets go of as
    that part comes by: `n` bubbles this tick, and `dragged` more where the surface closes on it. So one trail has the air of the whole body, which gathers toward
    the tail. Until the tail is past, a point is as wide as the body there and lies on its axis; then it is the water's."""
    m, j, last = P.shape[1], len(body), len(body) - 1
    u = math.sqrt(V[0] ** 2 + V[1] ** 2 + V[2] ** 2)
    slots, much, more = np.empty(m, np.int64), np.empty(m), np.empty(m)
    c, all_, all_more, before = 0, 0.0, 0.0, body[0, 0]
    for q in range(1, m - 3):
        s = (head[k] - q) % m
        if not on[k, s]:
            continue                                                                     # not the end: in a turn a point can be let go before an older one
        t = ((P[k, s, 0] - X[0]) * R[0, 2] + (P[k, s, 1] - X[1]) * R[1, 2] + (P[k, s, 2] - X[2]) * R[2, 2]) / l
        if t >= body[last, 0] or t < body[0, 0] - .2:
            on[k, s] = False
            for i in range(3):
                own[k, s, i] = DRAG * V[i]
            stir[k, s], wide[k, s] = churn, body[last, 2] * l
            continue
        i = 0
        while i < j - 2 and t > body[i + 1, 0]:
            i += 1
        f = min(max((t - body[i, 0]) / (body[i + 1, 0] - body[i, 0]), 0.0), 1.0)
        lo, hi = body[i], body[i + 1]
        up, w, leak = lo[1] + f * (hi[1] - lo[1]), lo[2] + f * (hi[2] - lo[2]), lo[3] + f * (hi[3] - lo[3])
        # sideways onto the body's axis: where it bends its way, the air goes round with it
        dx = X[0] + l * (t * R[0, 2] + up * R[0, 1]) - P[k, s, 0]
        dy = X[1] + l * (t * R[1, 2] + up * R[1, 1]) - P[k, s, 1]
        dz = X[2] + l * (t * R[2, 2] + up * R[2, 1]) - P[k, s, 2]
        step = math.sqrt(dx * dx + dy * dy + dz * dz)
        g = min(dt / .06, .9 * u * dt / max(step, 1e-6), 1.0)
        P[k, s, 0] += g * dx
        P[k, s, 1] += g * dy
        P[k, s, 2] += g * dz
        wide[k, s] = w * l
        slots[c], much[c], more[c] = s, leak * max(t - before, .01), math.exp(-((t - crossing) / .12) ** 2) + 1e-6
        all_ += much[c]
        all_more += more[c]
        before = t
        c += 1
    for q in range(c):
        s, a = slots[q], n * much[q] / all_ + dragged * more[q] / all_more
        if a > 0:
            radius[k, s] = (radius[k, s] * amount[k, s] + size * a) / (amount[k, s] + a)
            amount[k, s] += a


@fast
def _air(rows, dt, P, own, stir, wide, age, amount, radius, drift, water, held, alive, on, head, surface, life, gap):
    """One tick of every point: carried by the water, by the eddies, by what is left of the body's drag and by the lift of the air in it."""
    m = P.shape[1]
    for k in rows:
        some = False
        for s in range(m):
            if not alive[k, s]:
                continue
            if s == head[k] and held[k]:
                some = True
                continue
            if on[k, s]:
                if held[k]:                                                              # still round the body: its age counts from the tail
                    some = True
                    continue
                on[k, s] = False
            p, o, a = P[k, s], own[k, s], wide[k, s]
            age[k, s] += dt
            q = stir[k, s]
            speed = math.sqrt(o[0] ** 2 + o[1] ** 2 + o[2] ** 2)
            ml = amount[k, s] * 4.18879e-9 * radius[k, s] ** 3 * MEAN                     # m3
            share = min(ml / (8.0 * a * a * gap), .3)                                     # of that stretch's water that is air
            slow = 1 / (1 + dt * 2 * TAKE * speed / a)                                    # the same push for more water
            for c in range(3):
                o[c] *= slow
            o[1] += share * G * .67 * dt
            stir[k, s] = q / (1 + dt * .55 * q / a)
            a += (GROW * q + TAKE * speed) * dt
            wide[k, s] = a
            p[0] += (o[0] + drift[k, s, 0] + water[k, s, 0]) * dt
            p[1] += (o[1] + drift[k, s, 1] + water[k, s, 1]) * dt
            p[2] += (o[2] + drift[k, s, 2] + water[k, s, 2]) * dt
            up = surface - p[1]
            if up < 1.2 * a:                                                             # at the surface it flattens out and is gone
                if up < .5 * a:
                    p[1] = surface - .5 * a
                    o[1] = min(o[1], 0.0)
                wide[k, s] += .06 * dt
                amount[k, s] *= 1 - dt * .9 * (1 - max(up, 0.0) / (1.2 * a))
            if age[k, s] >= life:
                amount[k, s] = 0.0
            if amount[k, s] <= .01 and age[k, s] > .3 and amount[k, s - 1] <= .01:        # nothing on either side of it any more
                alive[k, s] = False
            else:
                some = True
        if not some:
            head[k] = -1


@fast
def _give(k, dt, x, y, z, vx, vy, vz, n, width, churn, size, ride, P, own, stir, wide, age, amount, radius, drift, held, alive, on, head, since, gap, every):
    """`n` bubbles into trail k at a place. The youngest point stays with the giver until it has gone `gap` metres (or `every` seconds), then it is
    left behind and the next begins. Two points ahead of it already lie at the giver, empty: no point is ever seen to jump."""
    m = P.shape[1]
    h = head[k]
    fresh = not held[k]
    if fresh:
        h = 0 if h < 0 else (h + 1) % m
    j = (h - 1) % m
    step = math.sqrt((x - P[k, j, 0]) ** 2 + (y - P[k, j, 1]) ** 2 + (z - P[k, j, 2]) ** 2)
    since[k] += dt
    if fresh or step >= gap or since[k] >= every:
        since[k] = 0.0
        _put(k, h, x, y, z, vx, vy, vz, width, churn, size, P, own, stir, wide, age, amount, radius, drift, alive)       # let go of here
        on[k, h] = ride
        h = (h + 1) % m
        j = (h - 1) % m
        held[k] = True
        head[k] = h
    for c in range(3):
        _put(k, (h + c) % m, x, y, z, vx, vy, vz, width, churn, size, P, own, stir, wide, age, amount, radius, drift, alive)
        alive[k, (h + c) % m] = c == 0
        on[k, (h + c) % m] = False
    amount[k, j] += n


@fast
def _put(k, s, x, y, z, vx, vy, vz, width, churn, size, P, own, stir, wide, age, amount, radius, drift, alive):
    P[k, s, 0], P[k, s, 1], P[k, s, 2] = x, y, z
    own[k, s, 0], own[k, s, 1], own[k, s, 2] = vx, vy, vz
    stir[k, s], wide[k, s], age[k, s], amount[k, s], radius[k, s] = churn, width, 0.0, 0.0, size
    drift[k, s, 0] = drift[k, s, 1] = drift[k, s, 2] = 0.0
    alive[k, s] = True


@fast
def _leak(dt, X, R, V, work, L, at, body, mirror, dry, cap, rub, squeeze, refill, entry, girth, surface, radius, one, place, wide, rate, size, dragged, cross, coat):
    """What each body gives this tick, a stream a column, the whole body's own the last: where, how wide, how many bubbles a second and how big. `coat`: ml held (at
    the surface's pressure). `dragged`: how many of the last column's come from the surface closing on it, and `cross` where that is."""
    share = 1.0
    for j in range(len(at)):
        share -= at[j, 3]
    for i in range(len(X)):
        l, u = L[i], math.sqrt(V[i, 0] ** 2 + V[i, 1] ** 2 + V[i, 2] ** 2)
        nose, tail = X[i, 1] - .45 * l * R[i, 1, 2], X[i, 1] + .50 * l * R[i, 1, 2]
        back = X[i, 1] + l * (.37 * girth * R[i, 1, 1] + .12 * R[i, 1, 2])
        deep = max(surface - X[i, 1], 0.0)
        # the air dragged under: the body's cross-section where it goes through the surface, and how fast it goes down there
        drag, crossing = 0.0, 0.0
        if nose < surface - .03 * l and V[i, 1] < -.05 and tail > surface - .05 * l and dry[i] > .02:
            crossing = min(max((surface - nose) / max(tail - nose, 1e-3), 0.0), 1.0)     # 0 the bill, 1 the tail
            around = math.sin(math.pi * min(crossing * .97 + .03, 1.0)) ** .6
            drag = entry * dry[i] * .25 * math.pi * (girth * l) ** 2 * around * -V[i, 1] * 1e6           # ml a second
        out = back > surface
        dry[i] += ((1.0 if out else 0.0) - dry[i]) * min(dt / (.35 if not out else .25), 1.0)       # just now in the air: the surface is still open over it
        if out:
            coat[i] += (cap[i] - coat[i]) * dt / refill
        leak = rub * u / l * (1 + 1.5 * work[i])
        leak += squeeze * abs(V[i, 1]) / (10.0 + deep)
        got = 0.0
        for j in range(len(at)):
            a = at[j]
            x, y, z = place[i, j, 0], place[i, j, 1], place[i, j, 2]
            for c in range(3):
                place[i, j, c] = X[i, c] + l * (a[0] * mirror[i] * R[i, c, 0] + a[1] * R[i, c, 1] + a[2] * R[i, c, 2])
            wide[i, j] = a[5] * l
            size[i, j] = radius * a[4]
            ml = a[3] * leak * coat[i] if place[i, j, 1] < surface - .01 else 0.0
            got += ml * dt
            if j == 0 and drag > 0 and not len(body):
                ml += drag
                size[i, j] = radius * (1 + .6 * drag / max(ml, 1e-9))
                wide[i, j] = max(a[5], .30 * girth) * l
                if place[i, j, 1] > surface - .02:                                       # its back is still in the air: where the surface closes on it
                    f = (crossing * .95 - .45) * l
                    for c in range(3):
                        place[i, j, c] = X[i, c] + f * R[i, c, 2]
                    place[i, j, 1] = min(place[i, j, 1], surface - .02)
            step = math.sqrt((place[i, j, 0] - x) ** 2 + (place[i, j, 1] - y) ** 2 + (place[i, j, 2] - z) ** 2)
            most = 1.35 * u * dt + .002
            if rate[i, j] > 2 and step > most:                                           # a stream that runs slides along the body, it does not hop
                f = most / step
                place[i, j, 0], place[i, j, 1], place[i, j, 2] = x + f * (place[i, j, 0] - x), y + f * (place[i, j, 1] - y), z + f * (place[i, j, 2] - z)
            rate[i, j] = ml / (one * size[i, j] ** 3)
        if len(body):
            j = len(at)
            for c in range(3):
                place[i, j, c] = X[i, c] + l * (body[0, 1] * R[i, c, 1] + body[0, 0] * R[i, c, 2])
            wide[i, j] = body[0, 2] * l
            wet = place[i, j, 1] < surface - .01
            ml, drag = max(share, 0.0) * leak * coat[i] if wet else 0.0, drag if wet else 0.0
            got += ml * dt
            size[i, j] = radius * (1 + .6 * drag / max(ml + drag, 1e-9))
            each = 1 / (one * size[i, j] ** 3)
            rate[i, j], dragged[i], cross[i] = (ml + drag) * each, drag * each, crossing * .95 - .45
        coat[i] = max(coat[i] - got, 0.0)


@fast
def _write(rows, P, wide, age, amount, radius, hold, head, alive, life, out):
    """The rows as they are sent (platform/bubbles.md): Unreal's axes, centimetres."""
    m = P.shape[1]
    out[:] = 0
    for i in range(len(rows)):
        k = rows[i]
        for s in range(m):
            a, b = out[i, 2 * s], out[i, 2 * s + 1]
            p = P[k, s]
            a[0], a[1], a[2], a[3] = -100 * p[2], 100 * p[0], 100 * p[1], 100 * wide[k, s]
            ahead = (s - head[k]) % m                              # 1: the next to be used again. It fades before it is taken
            f = min(max((ahead - 3) / 24, 0.0), 1.0) if ahead else 0.0
            if s == (head[k] - 1) % m:
                f = 1.0
            t = min(max((age[k, s] / life - .45) / .55, 0.0), 1.0)
            b[0], b[1], b[2] = age[k, s] * AGE_UNIT, amount[k, s] * f * (1 - t * t * (3 - 2 * t)), radius[k, s] * RADIUS_UNIT
            b[3] = hold[k] * AGE_UNIT


def _numbers(base: dict, changes: dict) -> dict:
    """The scene's numbers over the defaults. A 9 is made a 9.0, or numba would compile everything again for it."""
    unknown = set(changes) - set(DEFAULT)
    if unknown:
        raise ValueError(f"bubbles: no such number {sorted(unknown)}; there are {sorted(DEFAULT)}")
    return {k: v if k in ("rows", "first_row", "width", "points", "at", "body") else float(v) for k, v in {**base, **changes}.items()}


_warm = False


def _ready():
    """Every compiled part run once as the first Bubbles is made: otherwise the first breath, minutes in, would hold the world up while it compiles."""
    global _warm
    if _warm:
        return
    _warm = True
    air = Bubbles({"rows": 2, "points": 16, "width": 32}, surface=0.0)
    one = air.coats(1)
    for y in (.3, .05, -.3):
        one.follow(1 / 60, np.array([[0, y, 0.0]]), np.eye(3)[None], np.array([[0, -2.0, 0]]))
        air.step(1 / 60, lambda P: np.zeros_like(P))
        air.rows()


class Bubbles:
    """All of a scene's air. `spec`: the scene file's "bubbles" (DEFAULT has every name); surface: the water's height, metres."""

    def __init__(self, spec: dict | None = None, *, surface: float, seed: int = 0):
        self.spec = s = _numbers(DEFAULT, spec or {})
        n, m = int(s["rows"]), int(s["points"])
        if s["width"] < 2 * m:
            raise ValueError(f"bubbles: {m} points need rows of {2 * m} texels, not {s['width']}")
        self.surface, self.width, self.n, self.m = float(surface), int(s["width"]), n, m
        self.P, self.own, self.drift, self.water = (np.zeros((n, m, 3)) for _ in range(4))
        self.stir, self.wide, self.age, self.amount, self.radius = (np.zeros((n, m)) for _ in range(5))
        self.alive, self.held = np.zeros((n, m), bool), np.zeros(n, bool)
        self.on = np.zeros((n, m), bool)                           # a body's trail: the points that the body is still going through
        self.head, self.since, self.hold = np.full(n, -1), np.zeros(n), np.zeros(n)      # hold: how long the turning water keeps a bubble in its cloud
        self.new = np.ones(n, bool)                                # not in the message before: it must not be blended
        self.E, self.at = np.zeros((512, 8)), np.zeros(1, np.int64)              # place 3, push 3, size, age (0: none)
        self.rng = np.array([(seed * 2654435761 + 88172645463325252) % 2 ** 64], np.uint64)
        self.given: list = []
        self.breaths: list = []
        self.lost = 0                                              # air that found every row taken: report it, and give more rows if it is not 0
        self.tick = 0
        _ready()

    # ---- who gives air
    def coats(self, n: int, length=.65, **changes) -> "Coats":
        """`n` animals whose coat holds air; `changes`: numbers of the scene's block that differ for these."""
        self.given.append(Coats(self, n, length, _numbers(self.spec, changes)))
        return self.given[-1]

    def stream(self, at, ml_s: float, radius: float | None = None, velocity=(0, 0, 0), width: float = .01) -> "Stream":
        """Air without end from a place (or a function that gives it): `ml_s` may be changed while it runs; 0 stops it."""
        self.given.append(Stream(self, at, ml_s, radius or self.spec["radius_mm"], velocity, width))
        return self.given[-1]

    def breath(self, at, ml: float, seconds: float = .6, radius: float = 3.0, velocity=(0, 0, 0), width: float = .015) -> None:
        """So much air let go of within so many seconds; 0: at once."""
        self.breaths.append([Stream(self, at, ml / max(seconds, 1e-9), radius, velocity, width), float(seconds), float(ml)])

    def give(self, row: int, dt, place, velocity, count, width, churn, radius, hold=.05, every=.12, ride=False) -> int:
        """`count` bubbles into a trail now; returns its row (-1 in: a free one is taken; -1 out: none was free)."""
        if row < 0:
            free = np.flatnonzero(self.head < 0)
            if not len(free):
                self.lost += 1
                return -1
            row = int(free[0])
            self.alive[row] = self.on[row] = False
            self.amount[row] = 0.0
            self.held[row], self.new[row], self.hold[row] = False, True, hold
        _give(row, dt, *(float(q) for q in place), *(float(q) for q in velocity), float(count), float(width), float(churn), float(radius), bool(ride), self.P, self.own, self.stir, self.wide,
              self.age, self.amount, self.radius, self.drift, self.held, self.alive, self.on, self.head, self.since, float(self.spec["gap_m"]), float(every))
        return row

    def leave(self, row: int) -> None:
        """The giver lets go of its trail; the row is free again when the last of its air is gone."""
        self.held[row] = False

    # ---- time
    def step(self, dt: float, flow=None) -> None:
        for g in self.given:
            g._give(dt)
        for b in self.breaths:
            if b[1] <= 0:
                b[0]._give(1.0, b[2])
            else:
                b[0]._give(min(dt, b[1]))
            b[1] -= dt
            if b[1] <= 0:
                b[0].stop()
        self.breaths = [b for b in self.breaths if b[1] > 0]
        rows = np.flatnonzero(self.head >= 0)
        live = _eddies(self.E, dt, self.surface)
        if len(rows):
            _drift(rows, self.tick, self.P, live, self.drift, self.alive)
            if flow is not None and self.tick % 3 == 0:            # the scene's water changes slowly: three ticks old at most
                on = self.alive & (self.head >= 0)[:, None]
                self.water[on] = flow(self.P[on])
            _air(rows, dt, self.P, self.own, self.stir, self.wide, self.age, self.amount, self.radius, self.drift, self.water, self.held, self.alive,
                 self.on, self.head, self.surface, self.spec["life_s"], self.spec["gap_m"])
        self.tick += 1

    # ---- what is sent
    def points(self) -> tuple[np.ndarray, np.ndarray]:
        """(which trails, their texels (n, 2 x points, 4)) as the shader reads them; for films and tests."""
        rows = np.flatnonzero(self.head >= 0)
        out = np.zeros((len(rows), self.width, 4), np.float32)
        if len(rows):
            _write(rows, self.P, self.wide, self.age, self.amount, self.radius, self.hold, self.head, self.alive, self.spec["life_s"], out)
        return rows, out

    def rows(self) -> list:
        """For shapes.pack_shapes: (row, flags, range, texels)."""
        which, texels = self.points()
        out = [(self.spec["first_row"] + int(k), int(self.new[k]), None, t) for k, t in zip(which, texels)]
        self.new[:] = True
        self.new[which] = False
        return out

    def report(self) -> dict:
        return {"trails": int((self.head >= 0).sum()), "bubbles": int(self.amount.sum()), "lost": self.lost}


class Coats:
    """Animals whose coat holds air. `coat`: 0..1, how much is left in it: a number for the animal's own skin."""

    def __init__(self, air: Bubbles, n: int, length, s: dict):
        self.air, self.n = air, n
        self.L = np.broadcast_to(np.asarray(length, float), (n,)).copy()
        self.at, self.body = np.array(s["at"], float).reshape(len(s["at"]), -1), np.array(s["body"], float).reshape(len(s["body"]), -1)
        if len(self.at) and self.at.shape[1] != 6:
            raise ValueError("bubbles: each row of `at` is right, up, tail, share, size, width")
        if len(self.body) and (len(self.body) < 2 or self.body.shape[1] != 4 or (np.diff(self.body[:, 0]) <= 0).any()):
            raise ValueError("bubbles: `body` is two rows or more from the neck to the tail, each tail, up, width, how freely it leaks")
        if not len(self.at):
            self.at = np.zeros((0, 6))
        self.cap = s["coat_ml"] * (self.L / .65) ** 3
        self.ml, self.dry = self.cap.copy(), np.zeros(n)
        self.s, self.one = s, float(volume_ml(1.0))
        j = len(self.at) + bool(len(self.body))
        self.row = np.full((n, j), -1)
        self.place, self.wide, self.rate, self.size = np.zeros((n, j, 3)), np.zeros((n, j)), np.zeros((n, j)), np.ones((n, j))
        self.left = self.L * s["kink"] * np.linspace(.2, 1.0, n)
        self.side = np.stack([np.where(np.arange(n) % 2, 1.0, -1.0), np.linspace(0, 5.0, n)], 1)
        self.V, self.none, self.dragged, self.cross = np.zeros((n, 3)), np.zeros(n), np.zeros(n), np.zeros(n)
        self.X, self.R, self.mirror = np.zeros((n, 3)), np.zeros((n, 3, 3)), np.where(np.arange(n) % 2, -1.0, 1.0)

    @property
    def coat(self):
        return self.ml / self.cap

    def follow(self, dt, X, R, V, work=None) -> None:
        X, R, V = (np.ascontiguousarray(q, float) for q in (X, R, V))
        s, air = self.s, self.air
        self.V[:], self.X[:], self.R[:] = V, X, R
        _leak(dt, X, R, V, self.none if work is None else np.ascontiguousarray(work, float), self.L, self.at, self.body.reshape(-1, 4), self.mirror, self.dry, self.cap, s["rub"], s["squeeze"],
              s["refill_s"], s["entry"], s["girth"], air.surface, s["radius_mm"], self.one, self.place, self.wide, self.rate, self.size, self.dragged,
              self.cross, self.ml)
        _shed(X, V, dt, self.L, s["kick"], s["kink"], self.left, self.side, air.E, air.at, air.rng)

    def _give(self, dt):
        air = self.air
        for i, j in zip(*np.nonzero((self.rate > 4.0) | (self.row >= 0))):
            k = self.row[i, j]
            if self.rate[i, j] <= (4.0 if k < 0 else 2.0):
                if k >= 0:
                    air.leave(k)
                    self.row[i, j] = -1
                continue
            churn, whole, n = STIR * float(np.linalg.norm(self.V[i])), j == len(self.at), self.rate[i, j] * dt
            self.row[i, j] = k = air.give(k, dt, self.place[i, j], DRAG * self.V[i], 0.0 if whole else n, self.wide[i, j], churn, self.size[i, j], HOLD * self.L[i] / .65, ride=whole)
            if whole and k >= 0:
                a = self.dragged[i] * dt
                _ride(k, dt, self.X[i], self.R[i], self.V[i], self.L[i], self.body, n - a, a, self.cross[i], self.size[i, j], churn, air.P, air.own, air.stir, air.wide, air.amount, air.radius, air.on, air.head)


class Stream:
    """Air from one place."""

    def __init__(self, air, at, ml_s, radius, velocity, width):
        self.air, self.at, self.ml_s, self.radius, self.velocity, self.width, self.row = air, at, ml_s, radius, velocity, width, -1

    def _give(self, dt, ml=None):
        if self.ml_s <= 0:
            return self.stop()
        v = np.asarray(self.velocity, float)
        n = (self.ml_s * dt if ml is None else ml) / float(volume_ml(self.radius))
        self.row = self.air.give(self.row, dt, self.at() if callable(self.at) else self.at, v, n, self.width, .03 + .12 * float(np.linalg.norm(v)), self.radius)

    def stop(self):
        if self.row >= 0:
            self.air.leave(self.row)
            self.row = -1
