"""Those that live in one place: anemones, and whoever has a hole, a tube or a burrow.

None of them is an animal of ``animals.py``: each kind has a module of its own and its rows in the messages, after the cast's (docs/AQUARIUM.md
section 3). The world and its runner's parent, which only wants to know who there is, make the same list here; slots run through it in this order.

Each of them has ``live(w)``, one tick of the world (or, inside a ``Half``, ``live(w, dt)``: a step of so many seconds); ``rows(first)`` and
``groups(first)``, its ROSTER rows and STATE groups, with ``first`` the next free slot; ``who()`` in the same order, for the tools;
``control_list()``; and ``spots()``, rows of (x, y, z, metres) that are taken.
"""
from __future__ import annotations

import math

import numpy as np

from aquarium.service import protocol as P
from aquarium.service.world import compiled
from aquarium.service.world.anemones import Anemones
from aquarium.service.world.boat import Boat
from aquarium.service.world.firegoby import FireGobies
from aquarium.service.world.moray import Moray
from aquarium.service.world.treeworm import Treeworms
from aquarium.service.world.watchman import Watchmen


def halfway(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    """Records in the middle between a and b. One that hides, comes back or jumps stays as it was until b."""
    out, b = a.copy(), b.copy()                             # b may be read only: another kind of array to the compiler
    flat = out.view(np.uint8).reshape(-1, P.REC.itemsize)
    _halfway(flat, b.view(np.uint8).reshape(flat.shape), out["p"], b["p"], out["q"], b["q"])
    return out


@compiled.fast
def _halfway(a, b, pa, pb, qa, qb):
    """a: whole records in bytes, changed in place; their places and turns once more as numbers. The offsets are protocol.REC's."""
    for i in range(len(a)):
        jumps = (b[i, 27] & (P.TELEPORT | P.HIDDEN)) | (a[i, 27] & P.HIDDEN)
        a[i, 27] &= 255 - P.TELEPORT
        if jumps:
            continue
        for k in range(3):
            pa[i, k] = 0.5 * (pa[i, k] + pb[i, k])
        s = 0.0
        for k in range(4):
            s += float(qa[i, k]) * float(qb[i, k])
        s = -1.0 if s < 0 else 1.0                          # a turn and its negative are the same turn
        q0, q1, q2, q3 = (qa[i, 0] + s * qb[i, 0], qa[i, 1] + s * qb[i, 1], qa[i, 2] + s * qb[i, 2], qa[i, 3] + s * qb[i, 3])
        n = 32767.0 / max(1.0, math.sqrt(q0 * q0 + q1 * q1 + q2 * q2 + q3 * q3))
        qa[i, 0], qa[i, 1], qa[i, 2], qa[i, 3] = round(n * q0), round(n * q1), round(n * q2), round(n * q3)
        for k in (20, 22):                                  # phase and pect run round: the short way
            x, y = a[i, k] + 256 * int(a[i, k + 1]), b[i, k] + 256 * int(b[i, k + 1])
            m = (x + (((y - x + 32768) & 65535) - 32768) // 2) & 65535
            a[i, k], a[i, k + 1] = m & 255, m >> 8
        for k in (24, 25):                                  # amp, pamp
            a[i, k] = (int(a[i, k]) + int(b[i, k])) >> 1
        for k in (26, 28, 29, 30):                          # bend and k have a sign
            x, y = (int(a[i, k]) ^ 128) - 128, (int(b[i, k]) ^ 128) - 128
            a[i, k] = ((x + y) >> 1) & 255


class Half:
    """One of them that steps 30 times a second: on the ticks of its turn (0 or 1). The messages carry the middle between two steps and then
    the step, a sixtieth late, so what is drawn moves at 60. Everything else is asked of the one inside."""

    def __init__(self, inner, turn: int):
        self.inner, self.turn = inner, turn
        self.stepped, self.sent, self.old = False, False, None
        halfway(np.zeros(1, P.REC), np.zeros(1, P.REC))     # compiled now, not in the running tank

    def __getattr__(self, name):
        if name == "inner":                                 # not there yet: one being read back from a file (saved.py)
            raise AttributeError(name)
        return getattr(self.inner, name)

    def live(self, w) -> None:
        self.stepped = w.tick % 2 == self.turn
        if self.stepped:
            self.old, self.sent = self.sent or None, False  # what the last message said, if it was of the last step
            self.inner.live(w, 2 * w.dt)

    def groups(self, first: int) -> list[tuple[int, int, np.ndarray]]:
        if not self.sent:
            self.sent = self.inner.groups(first)
            if self.stepped and self.old:
                return [(i, k, halfway(a, b)) for (_, _, a), (i, k, b) in zip(self.old, self.sent)]
        return self.sent


def load(scene_dir, seed: int, night: float = 0.0, windows=None, w=None) -> list:
    """w: the World they live in. Without it the same rows, but the gobies, whose rows do not hang on where they live, are not given a place.
    Each keeps clear of those that are placed before it."""
    scene_dir, ground = scene_dir or "", w.terrain if w else None        # a world may have no scene
    anemones = Anemones.load(scene_dir, seed, night)
    moray = Moray.load(scene_dir, seed, night)
    worms = Treeworms.load(scene_dir, seed, night, windows, ground, anemones, moray.spots())
    taken = spots([moray, worms])
    watchmen = Watchmen.load(scene_dir, seed, night, windows if w else None, ground, taken)
    gobies = FireGobies.load(scene_dir, seed, night, w, np.concatenate([taken, watchmen.spots()]))
    boat = Boat.load(scene_dir, seed, ground.surface_y if ground else 0.0)
    return [anemones, Half(gobies, 0), Half(moray, 1), worms, Half(watchmen, 1), boat]


def nobody(seed: int) -> list:
    """The same list for a scene that has none of them."""
    return [Anemones([], seed), FireGobies([], seed, pairs=0), Moray([], seed), Treeworms.load("", seed), Watchmen([], seed, there=False),
            Boat(seed)]


def spots(settled: list) -> np.ndarray:
    return np.concatenate([np.zeros((0, 4)), *(s.spots() for s in settled)])


def rows(settled: list, first: int) -> np.ndarray:
    out = [np.zeros(0, P.ROST)]
    for s in settled:
        out.append(s.rows(first))
        first += len(out[-1])
    return np.concatenate(out)


def groups(settled: list, first: int) -> list[tuple[int, int, np.ndarray]]:
    out: list = []
    for s in settled:
        mine = s.groups(first)
        out += mine
        first += sum(len(g[2]) for g in mine)
    return out
