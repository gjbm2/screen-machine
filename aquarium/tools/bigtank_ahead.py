"""What every animal of the big tank sees coming (owner, 24 Dec: "animals are looking ahead and don't collide", and none of them ever slides
sideways to keep clear). An animal decides what it would like: a turn and a climb. `Ahead.steer` hands that back as it is when the way is free. When
it is not, it hands back the turn and climb nearest to it that are: of those the animal could make, it follows each for the next seconds, as its
body would answer, beside where every other animal and wall will be. Nothing here moves anything: the animal still swims there by itself.

An animal has:  pos, yaw, pitch, bank, w (rad/s), speed, rank, room (x0, x1, z_back),
                half (its half sizes in metres: sideways, up, along), hardest (rad/s), steepest (rad), lag (seconds its body takes to answer a turn)
and may have:   leans (radians it banks for each rad/s of its turn), tilt (radians it is rolling besides), steering (the turn and climb it is making),
passage() (all of where it is going, when it is at something that nothing can turn it from)
Everybody gives way, the one of lower rank the more.

    python -m aquarium.tools.bigtank_ahead       meetings of two, from every side: how near they come, with it and without
"""
from __future__ import annotations

import numpy as np
from numba import njit

EVERY = 6                                       # steps between two looks (ten a second)
STEP, SEEN = .5, 9.0                            # seconds: between two places on a track, and how far ahead it looks
TRACK = int(SEEN / STEP)
KEEPS = 3.0                                     # seconds the others' turns are taken to go on for: then straight on
LASTS = np.array([3.0, 8.0])                    # and its own: a swerve, or a turn right round (out of a corner only the long one leads)
SHARES = np.array([-1.0, -.72, -.5, -.3, -.15, 0.0, .15, .3, .5, .72, 1.0])       # the turns it weighs, of its hardest
CLIMBS = np.array([-1.0, -.5, 0.0, .5, 1.0])                                      # and the climbs
WATER, UNSURE = .45, .07                        # metres of water between two bodies it is content with, and how much more for each second ahead
YIELD, LESS = 9.0, .45                          # how much a meeting matters beside its own wish; the share of that for one of lower rank
GLASS, SIDES, SAND = .10, .25, .12              # metres it keeps from the glass, the other walls, and the sand and the surface
LEANS_IN = 1.0                                  # seconds in which one that banks into its turns does so (a big roll: some 55 degrees a second)
ROCK = .30                                      # and from a rock


@njit(cache=True)
def _sizes(half, pitch, bank):
    """Half sizes along its level axes (to its side, up, along its heading), as it is rolled and pitched now."""
    a, c, l = half
    side = np.sqrt((a * np.cos(bank)) ** 2 + (c * np.sin(bank)) ** 2)
    up = np.sqrt((c * np.cos(bank)) ** 2 + (a * np.sin(bank)) ** 2)
    return side, np.sqrt((up * np.cos(pitch)) ** 2 + (l * np.sin(pitch)) ** 2), np.sqrt((l * np.cos(pitch)) ** 2 + (up * np.sin(pitch)) ** 2)


@njit(cache=True)
def _track(pos, yaw, pitch, w, speed, turn, climb, lag, keeps, out):
    """Where it will be each STEP from now, if it asks for this turn and this climb for `keeps` seconds and then goes straight on: x, y, z, yaw."""
    x, y, z = pos
    ease, soft = 1 - np.exp(-STEP / lag), 1 - np.exp(-STEP / 1.2)
    for k in range(TRACK):
        on = 1.0 if k * STEP < keeps else 0.0
        before = w
        w += (turn * on - w) * ease
        pitch += (climb * (1.0 if k * STEP < KEEPS else 0.0) - pitch) * soft
        yaw += .5 * (before + w) * STEP
        level = speed * np.cos(pitch) * STEP
        x += level * np.sin(yaw)
        y += speed * np.sin(pitch) * STEP
        z -= level * np.cos(yaw)
        out[k, 0], out[k, 1], out[k, 2], out[k, 3] = x, y, z, yaw


@njit(cache=True)
def _banked(half, pitch, bank, w, turn, climb, lag, keeps, leans, tilt, out):
    """Its half sizes (as _sizes) at each place on that track. One that banks into its turns (`leans`: radians of bank for each rad/s) reaches far
    lower and higher there than it does now: a manta's wing tip some 90 cm. `tilt`: what it is rolling besides."""
    if leans == 0.0:
        out[:, 0], out[:, 1], out[:, 2] = _sizes(half, pitch, bank)
        return
    ease, soft, over = 1 - np.exp(-STEP / lag), 1 - np.exp(-STEP / 1.2), 1 - np.exp(-STEP / LEANS_IN)
    for k in range(TRACK):
        w += ((turn if k * STEP < keeps else 0.0) - w) * ease
        pitch += ((climb if k * STEP < KEEPS else 0.0) - pitch) * soft
        bank += min(max(min(max(leans * w + (tilt if k * STEP < KEEPS else 0.0), -1.25), 1.25) - bank, -1.2), 1.2) * over
        out[k, 0], out[k, 1], out[k, 2] = _sizes(half, pitch, bank)


@njit(cache=True)
def _reach(size, yaw, nx, ny, nz):
    """How far a body of these half sizes reaches from its middle along the direction n."""
    c, s = np.cos(yaw), np.sin(yaw)
    return np.sqrt(((c * nx + s * nz) * size[0]) ** 2 + (ny * size[1]) ** 2 + ((s * nx - c * nz) * size[2]) ** 2)


@njit(cache=True)
def _into(x, y, z, yaw, size, rocks):
    """How far, in metres, the body in this place would be nearer than ROCK to the rock it is nearest to (0: clear of them all). A rock is a box."""
    worst = 0.0
    for r in range(len(rocks)):
        x0, x1, y0, y1, z0, z1 = rocks[r]
        if y - size[1] - ROCK > y1:
            continue                                              # over it: the usual case
        dx, dy, dz = x - min(max(x, x0), x1), y - min(max(y, y0), y1), z - min(max(z, z0), z1)
        far = np.sqrt(dx * dx + dy * dy + dz * dz)
        if far < 1e-6:                                            # its middle is inside: the shortest way out is up
            worst = max(worst, y1 - y + size[1] + ROCK)
        elif far < ROCK + max(size[0], size[1], size[2]):
            worst = max(worst, ROCK + _reach(size, yaw, dx / far, dy / far, dz / far) - far)
    return worst


@njit(cache=True)
def _weigh(pos, yaw, pitch, w, speed, lag, half, bank, leans, tilt, hardest, steepest, turn, climb, last_t, last_c, tracks, sizes, share, room, sand, air, rocks):
    """(turn, climb, how near it comes): the best of what it could do. The wish itself is weighed first, and wins when nothing is in its way."""
    n, mine, broad = len(tracks), np.empty((TRACK, 4)), np.empty((TRACK, 3))
    best, take_t, take_c, nearest, plain = 1e18, turn, climb, 99.0, 99.0
    for i in range(-1, len(SHARES) * len(CLIMBS)):
        t = turn if i < 0 else SHARES[i // len(CLIMBS)] * hardest
        c = climb if i < 0 else CLIMBS[i % len(CLIMBS)] * steepest
        cost = ((t - turn) / hardest) ** 2 + .8 * ((c - climb) / steepest) ** 2 + .3 * ((t - last_t) / hardest) ** 2 + .2 * ((c - last_c) / steepest) ** 2
        if cost >= best:
            continue
        for keeps in LASTS:
            total = cost
            _track(pos, yaw, pitch, w, speed, t, c, lag, keeps, mine)
            _banked(half, pitch, bank, w, t, c, lag, keeps, leans, tilt, broad)
            near = 99.0
            for j in range(n):
                worst = 0.0
                for k in range(TRACK):
                    dx, dy, dz = mine[k, 0] - tracks[j, k, 0], mine[k, 1] - tracks[j, k, 1], mine[k, 2] - tracks[j, k, 2]
                    far = np.sqrt(dx * dx + dy * dy + dz * dz) + 1e-9
                    if far > 7.0:
                        continue
                    nx, ny, nz = dx / far, dy / far, dz / far
                    gap = far - _reach(broad[k], mine[k, 3], nx, ny, nz) - _reach(sizes[j, k], tracks[j, k, 3], nx, ny, nz)
                    near = min(near, gap)
                    want = WATER + UNSURE * k * STEP
                    if gap < want:
                        worst = max(worst, min((want - gap) / want, 3.0) ** 2 * np.exp(-k * STEP / 6.0))
                total += YIELD * share[j] * worst
            wall = 0.0
            for k in range(TRACK):
                fade = np.exp(-k * STEP / 3.0)
                y, a, size = mine[k, 1], mine[k, 3], broad[k]
                over = 2.0 * max(mine[k, 2] + _reach(size, a, 0.0, 0.0, 1.0) + GLASS, 0.0)
                across, deep = _reach(size, a, 1.0, 0.0, 0.0) + SIDES, _reach(size, a, 0.0, 0.0, 1.0) + SIDES
                over += max(mine[k, 0] + across - room[1], 0.0) + max(room[0] - mine[k, 0] + across, 0.0) + max(room[2] - mine[k, 2] + deep, 0.0)
                over += max(sand + SAND + size[1] - y, 0.0) + max(y + size[1] + SAND - air, 0.0)
                if len(rocks):
                    over += _into(mine[k, 0], y, mine[k, 2], a, size, rocks)
                wall = max(wall, over * fade)
            total += 14.0 * wall
            if i < 0:
                plain = min(plain, near)
            if total < best:
                best, take_t, take_c, nearest = total, t, c, near
    return take_t, take_c, nearest, plain


class Ahead:
    """One for a tank. Its animals call `steer` once a step; each looks ten times a second, on steps of its own, and holds its answer between."""

    def __init__(self, animals, sand: float, air: float, rocks=()):
        """`rocks`: boxes [x0, x1, y0, y1, z0, z1], metres."""
        self.animals, self.sand, self.air = list(animals), float(sand), float(air)
        self.rocks = np.array([r for r in rocks], float).reshape(-1, 6)
        self.kept = {id(a): [k % EVERY, 0.0, 0.0, 0.0, 0.0, 99.0, 99.0] for k, a in enumerate(self.animals)}
        self.order = {id(a): -k for k, a in enumerate(self.animals)}     # equal ranks: the one earlier in the cast goes first, as in World._apart (never the address: it differs run to run)
        for a in self.animals:                  # and the compiled code is ready before the first step
            self._look(a, 0.0, 0.0, self.kept[id(a)])

    def steer(self, a, turn: float, climb: float) -> tuple[float, float]:
        kept = self.kept[id(a)]
        kept[0] += 1
        if kept[0] % EVERY == 0:
            self._look(a, float(turn), float(climb), kept)
        return turn + kept[1], climb + kept[2]                    # its own wish goes on changing between two looks: what it holds is how far aside

    def near(self, a) -> float:
        """How near it now expects to come to anybody, metres between their outlines (99: nobody is coming)."""
        return self.kept[id(a)][5]

    @staticmethod
    def track(o):
        """Where another will be, and half its size there, at each STEP: its own word for it if it has one (`passage`), else as it is steering now."""
        told = o.passage() if hasattr(o, "passage") else None
        if told is not None:
            return told
        turn, climb = map(float, getattr(o, "steering", (o.w, o.pitch)))
        out, wide, half = np.empty((TRACK, 4)), np.empty((TRACK, 3)), tuple(map(float, o.half))
        _track(tuple(map(float, o.pos)), float(o.yaw), float(o.pitch), float(o.w), float(o.speed), turn, climb, float(o.lag), KEEPS, out)
        _banked(half, float(o.pitch), float(o.bank), float(o.w), turn, climb, float(o.lag), KEEPS, float(getattr(o, "leans", 0.0)), float(getattr(o, "tilt", 0.0)), wide)
        return out, wide

    def _look(self, a, turn, climb, kept):
        mine = np.array(_sizes(tuple(map(float, a.half)), a.pitch, a.bank))
        reach, tracks, sizes, share = float(a.speed) * SEEN + mine.max(), [], [], []
        for o in self.animals:
            if o is a or np.linalg.norm(o.pos - a.pos) > reach + o.speed * SEEN + max(o.half) + 1.0:
                continue
            out, wide = self.track(o)
            tracks.append(out)
            sizes.append(wide)
            share.append(1.0 if (o.rank, self.order[id(o)]) > (a.rank, self.order[id(a)]) else LESS)
        r, (x, _, z) = self.rocks, a.pos
        r = r[(r[:, 0] - x < reach) & (x - r[:, 1] < reach) & (r[:, 4] - z < reach) & (z - r[:, 5] < reach)]
        tracks = np.array(tracks) if tracks else np.empty((0, TRACK, 4))
        t, c, near, plain = _weigh(tuple(map(float, a.pos)), float(a.yaw), float(a.pitch), float(a.w), float(a.speed), float(a.lag), tuple(map(float, a.half)),
                                   float(a.bank), float(getattr(a, "leans", 0.0)), float(getattr(a, "tilt", 0.0)), float(a.hardest),
                                   float(a.steepest), turn, climb, turn + kept[1], climb + kept[2], tracks, np.array(sizes, float).reshape(-1, TRACK, 3),
                                   np.array(share, float), np.array(a.room, float), self.sand, self.air, r)
        kept[1], kept[2], kept[5], kept[6] = t - turn, c - climb, near, plain
