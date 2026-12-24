"""Turns that come out of the bend: a curvature pulse that runs from head to tail, and the heading as its integral.

A fish does not turn and then look bent: it throws a bend down its body, and that turns it. ``turn_by`` starts one, ``bend``
says how far a nose came round in a tick, and ``K`` is the curvature (per body length, + = to the right) at 0.30, 0.55
and 0.80 of the way from snout to tail. Model and sources: research_notes/Aquarium animal motion/model.md section 6.
"""
from __future__ import annotations

import math
from collections import namedtuple

import numpy as np
from scipy.interpolate import PchipInterpolator

from aquarium.service.world.compiled import fast, part

# one filmed turn of 156 degrees, peak 1 (Yawc, model.md 6.1)
_AT = [0, .15, .28, .41, .51, .64, .82, 1]
_K = [[0, 0, 0], [.364, .196, -.581], [.721, .782, -.052], [.771, 1, .484], [.465, .875, .889], [.123, .501, .862],
      [.006, .228, .527], [0, 0, 0]]
ROWS = 1024
TABLE = PchipInterpolator(_AT, np.array(_K))(np.linspace(0, 1, ROWS + 1))
_rate = np.maximum(TABLE[:, 0] + TABLE[:, 1], 0)
YAW = np.r_[0, np.cumsum(_rate[1:] + _rate[:-1])]
YAW /= YAW[-1]
SMALL, WHOLE = math.radians(2), math.radians(75)        # turns not worth a pulse, and the most one pulse does
NEXT = 0.62                                         # of the first pulse done when the rest of the turn follows
RING = 90                                           # ticks of turning remembered
FULL = 6.5                                          # curvature of the tightest C-start, for a spine of 30 joints or more


FIELDS = "p_turn p_peak p_T p_age slot later stroke K most quick top ring".split()
Spines = namedtuple("Spines", FIELDS)


class Bends:
    """Two pulses at most run at once in each animal, and whatever the way it swims adds."""

    def __init__(self, L, joints):
        n = len(L)
        self.p_turn, self.p_peak = np.zeros((n, 2)), np.zeros((n, 2))                 # the pulses: turn, peak, length and age
        self.p_T, self.p_age = np.full((n, 2), 0.2), np.full((n, 2), 9.0)
        self.slot, self.later = np.zeros(n, int), np.zeros(n)       # the last one started, and the turn still to come
        self.stroke = np.zeros(n, bool)                             # that is the stroke back out of a C, not more of the same
        self.K, self.most = np.zeros((n, 3)), FULL * np.minimum(1, joints / 30)       # Brainerd & Patek 1998
        self.quick = 0.25 * (L / 0.07) ** 0.6
        self.top = np.radians(730) * np.sqrt(np.minimum(1, 0.07 / L))                 # turning reef fish: Gerstner
        self.ring, self.now = np.zeros((RING, n)), 0
        nobody = np.zeros(0, int)                                   # compiled now, not when the first one is startled
        self.turn_by(nobody, 0.0), self.flick(nobody, 0.0)

    def _rows(self) -> Spines:
        return Spines(*[getattr(self, f) for f in FIELDS])

    def clear(self, k) -> None:
        self.p_age[k], self.later[k], self.K[k], self.ring[:, k] = 9.0, 0.0, 0.0, 0.0

    def turn_by(self, k, angle, then=0.0) -> None:
        """Turn animals k by so many radians (+ = right), and by ``then`` straight after."""
        k = np.atleast_1d(k)
        _turn_by(self._rows(), k, *(np.ascontiguousarray(np.broadcast_to(x, k.shape), float) for x in (angle, then)))

    def c_start(self, k, angle, T1) -> None:
        """A startle: a C in T1 seconds, and a stroke the other way out of it (Chadwell 2012)."""
        sign = np.where(angle < 0, -1.0, 1.0)
        bend = 1.223 * np.degrees(np.abs(angle)) + 31.1
        self._begin(k, 1.2 * angle, np.minimum(6.27 / 202 * bend, self.most[k]) * sign, T1 / 0.41, -0.2 * angle)

    def flick(self, k, side) -> None:
        """The jerk of the head that tears a mouthful off."""
        k = np.atleast_1d(k)
        self._begin(k, np.radians(10) * side, 2.0 * side, 0.17, -np.radians(10) * side)

    def _begin(self, k, turn, peak, T, back) -> None:
        _begin_all(self._rows(), k, *(np.ascontiguousarray(np.broadcast_to(x, k.shape), float) for x in (turn, peak, T, back)))


# ------------------------------------------------------------------ compiled: ``b`` is Spines, or animals.Rows, which has them all
@part
def _begin(b, i, turn, peak, T):
    j = 1 if b.p_age[i, 1] / b.p_T[i, 1] > b.p_age[i, 0] / b.p_T[i, 0] else 0        # in the place of the one that is further on
    b.slot[i] = j
    b.p_turn[i, j], b.p_peak[i, j], b.p_T[i, j], b.p_age[i, j] = turn, peak, T, 0.0


@part
def _more(b, i, turn):
    if abs(turn) > SMALL:
        deg = math.degrees(abs(turn))
        bend = 1.223 * deg + 31.1 if deg >= 60 else 1.74 * deg
        peak = min(6.27 / 202 * bend, b.most[i])
        _begin(b, i, turn, peak if turn > 0 else -peak, max(b.quick[i], 2.3 * abs(turn) / b.top[i]))


@part
def turning(b, i):
    """Still in the first part of a turn: a fish does not kick again before it is through that."""
    return b.p_age[i, 0] < NEXT * b.p_T[i, 0] or b.p_age[i, 1] < NEXT * b.p_T[i, 1]


@part
def turn_one(b, i, angle, then):
    # a new wish in the middle of a turn: what is still coming of that one counts
    for j in (0, 1):
        angle -= b.p_turn[i, j] * (1 - YAW[int(min(b.p_age[i, j] / b.p_T[i, j], 1.0) * ROWS + 0.5)])
    first = 0.55 * angle if abs(angle) > WHOLE else angle
    b.later[i], b.stroke[i] = angle - first + then, False
    _more(b, i, first)


@fast
def _turn_by(b, k, angle, then):
    for n in range(len(k)):
        turn_one(b, k[n], angle[n], then[n])


@fast
def _begin_all(b, k, turn, peak, T, back):
    for n in range(len(k)):
        i = k[n]
        _begin(b, i, turn[n], peak[n], T[n])
        b.later[i], b.stroke[i] = back[n], True


@part
def bend(b, i, now, dt, v, steady):
    """The turn of this tick, radians, out of the pulses. A ``steady`` one turns at its ``rate``, its nose at ``front``."""
    if b.later[i] != 0:
        j = b.slot[i]
        if b.p_age[i, j] >= (0.5 if b.stroke[i] else NEXT) * b.p_T[i, j]:
            turn, b.later[i] = b.later[i], 0.0
            if b.stroke[i]:
                _begin(b, i, turn, -0.6 * b.p_peak[i, j], b.p_T[i, j])
            else:
                _more(b, i, turn)
    turned = k0 = k1 = k2 = 0.0
    for j in (0, 1):
        age, T = b.p_age[i, j], b.p_T[i, j]
        if age < T:
            was, at = int(age / T * ROWS + 0.5), int(min((age + dt) / T, 1.0) * ROWS + 0.5)
            b.p_age[i, j] = age + dt
            turned += b.p_turn[i, j] * (YAW[at] - YAW[was])
            peak = b.p_peak[i, j]
            k0, k1, k2 = k0 + peak * TABLE[at, 0], k1 + peak * TABLE[at, 1], k2 + peak * TABLE[at, 2]
    # steady swimmers lie along the path they swim: each part bends as the nose did when it was there
    b.ring[now, i] = b.rate[i]
    if steady:
        slow = max(v, 0.9 * b.L[i])
        back, most = b.L[i] / slow / dt, 2.7
        r1 = b.ring[(now - int(min(0.17 * back + 0.5, RING - 1.0))) % RING, i]
        r2 = b.ring[(now - int(min(0.42 * back + 0.5, RING - 1.0))) % RING, i]
        k0 += min(max(b.front[i] * b.L[i] / slow, -most), most)
        k1 += min(max(r1 * b.L[i] / slow, -most), most)
        k2 += min(max(r2 * b.L[i] / slow, -most), most)
    b.K[i, 0], b.K[i, 1], b.K[i, 2] = k0, k1, k2
    return turned
