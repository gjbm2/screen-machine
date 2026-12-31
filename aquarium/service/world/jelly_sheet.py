"""A moon jelly as limp sheets carried by water: one animal's body and how it swims, worked out for LANES animals side by side.

    block = Block(range(LANES))                       # that many animals, each its own by its number; they lie at (0, 0, 0)
    block.put(3, (0.2, 1.0, 0.1))                     # one of them somewhere else (page units, below), as it is
    block.walls[:, 3] = -6, 6, 0, 9, -3.5, 3.5        # its tank: low and high x, y, z
    block.step(T, others, me)                         # one step for all of them
    block.sample(points, middle)                      # every point about its animal's middle, as the message wants them, and the middles

It is the animal of the live page the owner judged the movement on (research_notes/Aquarium views/prototypes/jelly-silk; the why of every number:
jellies-motion.md beside it). The bell is a sheet of NM meridians by NR rings, the four arms are sheets, the rim threads are limp lines.
Links between the points keep their lengths softly; the muscle shortens those round the bell. Nothing moves the animal but this: each
piece of the bell pushes on the water it sweeps through, harder the faster it goes, so the quick closing beats the slow opening. The water
thrown out rolls up into rings, and arms and threads are carried by all of it.

**Units:** a "unit" is an open bell radius of 13 cm (UNIT_M). A block's points are in bell radii of each animal (size x unit), its places and
walls in units; seconds. Axes: x to the viewer's right, y away from the glass, z up.

**How it is fast.** Every number of LANES animals lies side by side, so that one instruction works on eight of them at once: sixteen cost
little more than two would by themselves. For that the links of all animals are taken in the same order (each animal has its own lengths), everything is single precision,
points are kept near the animal's own middle (`org` says where that is) so that single precision is enough, and what each animal decides by
itself (its beats, the rings it throws) is worked out one animal at a time.
"""
from __future__ import annotations

import math
from collections import namedtuple

import numpy as np
from numba import njit

F = np.float32
LANES = 16
UNIT_M = 0.13                                       # a bell radius of size 1, in metres
SUBS, HZ = 3, 45                                    # parts of a step, steps a second: what the numbers below were found with

fast = njit(cache=True, fastmath=True, error_model="numpy")
beside = njit(cache=True, fastmath=True, error_model="numpy", nogil=True)          # what may run on a thread of its own, beside the tick
part = njit(fastmath=True, error_model="numpy")

# ---------------------------------------------------------------- the points
NM, NR, NA, NL, NW, NT = 32, 10, 4, 28, 5, 11       # meridians, rings; arms, points along, across; points of a rim thread
NB = NM * NR
NF = NB + NA * NL * NW                              # bell and arms: what the links hold together
N = NF + NM * NT
NP = NT + 1                                         # a thread's points with its root on the rim
TAU = 2 * math.pi

# numba keeps an index that cannot be negative simple enough for the vector units only if it is unsigned, and so are its constants
U = np.uint64
V1, V2, V3 = U(LANES), U(2 * LANES), U(3 * LANES)
U0, U1, U2, U3, U4 = U(0), U(1), U(2), U(3), U(4)
uNB, uNF, uNR, uNM, uNP = U(NB), U(NF), U(NR), U(NM), U(NP)

# ---------------------------------------------------------------- its nature (lengths in bell radii)
STEER, TURN = -1.1, 1.6                             # the outside of a turn squeezes harder; more so when pressed for room
INWARD, SINK, SWIRL = .045, .025, .006              # the water at a wall leans away from it; a resting animal sinks; the tank's slow round
ARM, SLIP, WAKE, STILL, LEN, CARRY, LIGHT_ARM = .045, .8, .5, .03, 2.5, 1.6, 24.0      # arms: give, slip lengthwise, how rough the water behind it is, and a still tank's
REST, SPARK, STOP, COST, QUICK, SLACK, SOFT, PAUSE, SPENT, OVER = 34.0, .14, .12, .15, .45, .4, .45, .9, 4.5, .35     # its strength: seconds to win it back, how readily it sets off, when it is spent,
                                                    # what a quick beat costs, how much quicker it closes and opens at full effort, how shallow when spent, its pauses, how quick beats overlap
STIR = 6                                            # ticks between two looks of a speck at the water round it
ROW, SHED, HOLD, RIDE, GEL, WATER, SPIN, DRAG, DRAG0, BEND = 11.0, 3.2, 2.0, .55, .45, 1.1, .12, .45, .03, -1.6
SKIN, APART, PRESSED = .03, .05, .6                 # how near a wall a point can come; the water between two bells holds them apart: a little from afar, hard when they press
SMOOTH = .3                                         # how fast the gel evens out what neighbours do
T_RATIO, T_KAP, T_C, T_CAP, T_HEM, T_EB, T_EW, T_LEN, T_BS, T_EV, T_FE, T_TB, T_SOFT = 4.0, .5, .7, .16, .25, .05, .13, .6, .5, .15, .15, .05, .04        # the rim threads
LOST = [[0, 0], [.3, .03], [.45, .05], [.6, .10], [.72, .16], [.83, .22], [.92, .29], [1.01, .36]]          # how much of its width each ring gives up when shut

# ---------------------------------------------------------------- one animal's numbers, a row each in `sc` (float64)
(S_SIZE, S_TEMPO, S_T, S_T0, S_NEXT, S_LAST, S_FUEL, S_V, S_FIT, S_UP, S_DN, S_JIT, S_AIMT, S_PUSH, S_W1, S_MW, S_SP, S_OPEN, S_OT0, S_OUP, S_ODN,
 S_POWER, S_REST, S_LASTC, S_RUN, S_HASRV, S_NFREE, S_HASFED, S_NRING, S_BEATS, NSC) = range(31)
# a ring of rolling water: its middle 0-2, its axis 3-5, then radius, strength, thickness, still being fed, age
R_R, R_G, R_E, R_ON, R_AGE, NRG = 6, 7, 8, 9, 10, 11
RINGS = 5                                           # of each kind, the newest first; in `rings` one more, the one held under the bell
F_S, F_G, F_AGE, F_R, F_Z, F_E = range(6)           # the ring now being fed at the rim, as the threads feel it
# what the vector loops read of each animal, in `w`: LANES numbers each
(W_TA, W_UP, W_DN, W_LEN, W_TB, W_OUP, W_ODN, W_OLEN, W_POW, W_F, W_OX, W_OY, W_OZ, W_AX, W_AY, W_AZ, W_WIDE, W_CX, W_CY, W_CZ, W_DX, W_DY, W_DZ, W_SUMX, W_SUMY, W_SUMZ,
 W_SX, W_SY, W_SZ, W_VX, W_VY, W_VZ, W_RX, W_RY, W_RZ, W_0X, W_0Y, W_0Z, W_PX, W_PY, W_PZ, W_LX, W_LY, W_LZ, W_SIZE, W_ISIZE, W_WX, W_WY, W_WZ, W_HX, W_HZ, W_NEAR, W_FAR,
 W_WAKE, W_HEM, W_RIDE, W_ORX, W_ORY, W_ORZ, W_SAX, W_SAY, W_SAZ, W_TWX, W_TWY, W_TWZ, W_R9, W_Z9, W_FEDR, W_FEDZ, W_FEDE, W_FEDG,
 W_LOX, W_LOY, W_LOZ, W_HIX, W_HIY, W_HIZ) = [U(i * LANES) for i in range(77)]

St = namedtuple("St", "sc w rng X P V U Wt F Sg L Le act mus aim rv org rings S thL B free fed Rk C Cp waves walls")
Links = namedtuple("Links", "I J WI WJ G bell mu me")


# ---------------------------------------------------------------- quick maths, good to a few parts in a million, in a form the vector units take
C1, C3, C5, C7, C9, C11 = [F((-1) ** k * (math.pi / 2) ** (2 * k + 1) / math.factorial(2 * k + 1)) for k in range(6)]
HALF, ONE, TWO, ZERO, FOURTH, EPS9, EPS6 = F(.5), F(1), F(2), F(0), F(4), F(1e-9), F(1e-6)
ROOT2, LN2, LNR2, THIRD, FIFTH, SEVENTH = F(math.sqrt(2)), F(math.log(2)), F(.5 * math.log(2)), F(1 / 3), F(1 / 5), F(1 / 7)
LOG2E = F(1 / math.log(2))
E1, E2, E3, E4, E5, E6 = [F(math.log(2) ** k / math.factorial(k)) for k in range(1, 7)]
I_MANT, I_ONE, I_EXP, I_BIAS = 0x007FFFFF, 0x3F800000, 23, 127


@part
def _quarter(x):
    """sin(pi/2 x) for x in -1..1."""
    z = x * x
    return x * (C1 + z * (C3 + z * (C5 + z * (C7 + z * (C9 + z * C11)))))


@part
def _sin1(x):
    """sin(2 pi x): x in turns."""
    y = (x - np.rint(x)) * FOURTH                   # -2..2 quarter turns
    y = TWO - y if y > ONE else y
    y = -TWO - y if y < -ONE else y
    return _quarter(y)


@part
def _log(x):
    """The natural logarithm of an ordinary number above 0."""
    i = F(x).view(np.int32)
    m = np.int32((i & I_MANT) | I_ONE).view(np.float32)
    s = (m - ROOT2) / (m + ROOT2)
    z = s * s
    return F(np.int32((i >> I_EXP) - I_BIAS)) * LN2 + LNR2 + TWO * s * (ONE + z * (THIRD + z * (FIFTH + z * SEVENTH)))


@part
def _exp(x):
    """e to the x, for x from -80 to 80."""
    x = x * LOG2E
    n = np.rint(x)
    f = x - n
    p = ONE + f * (E1 + f * (E2 + f * (E3 + f * (E4 + f * (E5 + f * E6)))))
    return p * np.int32((np.int32(n) + I_BIAS) << I_EXP).view(np.float32)


@part
def _clip(x, a, b):
    return a if x < a else b if x > b else x


# ---------------------------------------------------------------- chance: each animal its own, in the order it uses it
M32 = 0xFFFFFFFF


class Rng:
    """A small stream of chance (mulberry32), the same here and in the compiled code: u() even, n() a bell curve."""

    def __init__(self, s: int):
        self.a = np.array([int(s) & M32], np.int64)

    def u(self, lo=0.0, hi=1.0) -> float:
        return _ru(self.a, 0, lo, hi)

    def n(self, m=0.0, s=1.0) -> float:
        return m + s * _rn(self.a, 0)


@njit(cache=True)
def _ru(rng, l, lo, hi):
    a = (rng[l] + 0x6D2B79F5) & M32
    rng[l] = a
    t = ((a ^ (a >> 15)) * (1 | a)) & M32
    t = ((t + (((t ^ (t >> 7)) * (61 | t)) & M32)) & M32) ^ t
    return lo + (hi - lo) * (((t ^ (t >> 14)) & M32) / 4294967296.0)


@njit(cache=True)
def _rn(rng, l):
    r = math.sqrt(-2 * math.log(1 - _ru(rng, l, 0.0, 1.0)))
    return r * math.cos(TAU * _ru(rng, l, 0.0, 1.0))


# ---------------------------------------------------------------- the tank's own water: slow swirls of every size, shared by all, never the same twice
def eddies(R: Rng, n=26, lo=2.2, hi=9.0, speed=.028) -> np.ndarray:
    """n rows: three of how fast its phase goes along x, y, z (radians a unit), three of its speed (units a second), its phase, its phase's rate."""
    E = np.zeros((n, 8))
    for e in range(n):
        k = np.array([R.n(), R.n(), R.n()])
        k /= np.linalg.norm(k)
        lam = math.exp(R.u(math.log(lo), math.log(hi)))
        b = np.array([R.n(), R.n(), R.n()])
        a = np.array([k[1] * b[2] - k[2] * b[1], k[2] * b[0] - k[0] * b[2], k[0] * b[1] - k[1] * b[0]])
        amp = speed * (lam / hi) ** .45 * math.sqrt(2 / n) * 1.6
        E[e, :3], E[e, 3:6] = k * TAU / lam, a / np.linalg.norm(a) * amp
        E[e, 6] = R.u(0, 6.3)
        E[e, 7] = R.n(0, .35) / math.sqrt(lam)
    return E


SLOW, FINE = eddies(Rng(5)), eddies(Rng(11), 10, .55, 2, 1)       # FINE: the small rough stuff, times how rough it is where a point is
WAVES = np.concatenate([SLOW, FINE])
uSLOW, uWAVES, uSEVEN = U(len(SLOW)), U(len(WAVES)), U(7)


# ---------------------------------------------------------------- how it is put together
def bid(m, r):
    return (m % NM) * NR + r


def aid(a, i, j):
    return NB + ((a % NA) * NL + i) * NW + j


def _lost(q):
    i = 0
    while i < 6 and q > LOST[i + 1][0]:
        i += 1
    (a, b), (c, d) = LOST[i], LOST[i + 1]
    return b + (d - b) * _clip((q - a) / (c - a), 0.0, 1.0)


RQ = [(k + .35) / (NR - .65) for k in range(NR)]
LAG = np.array([.16 * min(max((q - .5) / .5, 0), 1) for q in RQ], F)          # the rim follows the shoulder, a sixth of a beat late


def _topology() -> tuple:
    """The links, the same for every animal: from, to, give, the muscle's share, the muscle that works it; and for the arms' links which length
    of `_arm_lengths` they have (-1: as far apart as its ends lie, times `far`)."""
    C = []

    def add(i, j, k, mu=0.0, me=0, far=1.0, own=(-1, 0, 0, 0)):
        C.append((i, j, k, mu, me, far, *own))
    for m in range(NM):
        for k in range(NR):
            q = RQ[k]
            soft, bend, mus, at = 1e-5 + 6e-4 * q ** 3, 5e-5 + 3.5e-3 * q ** 6, _lost(q) / .36, m * NR + k
            sl = 1 + .05 * min(max((q - .6) / .4, 0), 1) ** 2
            add(bid(m, k), bid(m + 1, k), soft, mus, at, sl)
            add(bid(m, k), bid(m + 2, k), bend, mus, at, sl)
            add(bid(m, k), bid(m + 4, k), bend * 1.5, mus, at, sl)
            add(bid(m, k), bid(m + 7, k), 3e-4 + .03 * q ** 4, mus, at)
            if k < 6 and m < NM / 2:
                add(bid(m, k), bid(m + NM // 2, k), 2e-4 + 4e-3 * q * q, mus, at)
            if k < NR - 1:
                add(bid(m, k), bid(m, k + 1), soft)
                add(bid(m, k), bid(m + 1, k + 1), soft * 20 + 1e-3, .5 * mus, at)
                add(bid(m + 1, k), bid(m, k + 1), soft * 20 + 1e-3, .5 * mus, at)
            if k < NR - 2:
                add(bid(m, k), bid(m, k + 2), bend)
            if k < NR - 4:
                add(bid(m, k), bid(m, k + 4), bend * 2)
        if m < NM / 2:
            add(bid(m, 0), bid(m + NM // 2, 0), 1e-5)
            add(bid(m, 2), bid(m + NM // 2, 2), 2e-3)
    for a in range(NA):
        for i in range(NL):
            for j in range(NW):
                s, q = i / (NL - 1), abs(j - 2) / 2
                if j < NW - 1:
                    add(aid(a, i, j), aid(a, i, j + 1), 1e-4, own=(0, a, i, j))
                if j < NW - 2:
                    add(aid(a, i, j), aid(a, i, j + 2), .004 if i < 6 else .03 + .15 * s, own=(1, a, i, j))
                if j == 0 and i < 6:
                    add(aid(a, i, 0), aid(a + 3, i, NW - 1), 1e-4 if i < 4 else .01 * (i - 3), own=(2, a, i, j))
                if i < NL - 1:
                    add(aid(a, i, j), aid(a, i + 1, j), ARM * (.5 + s) * (1 if q < .1 else 1.6), own=(3, a, i, j))
                    if j < NW - 1:
                        add(aid(a, i, j), aid(a, i + 1, j + 1), .05, own=(4, a, i, j))
                        add(aid(a, i, j + 1), aid(a, i + 1, j), .05, own=(4, a, i, j))
                if i < NL - 2:
                    add(aid(a, i, j), aid(a, i + 2, j), .12 if q > .1 else .06, own=(5, a, i, j))
                if i < NL - 5 and j % 2 == 0:
                    add(aid(a, i, j), aid(a, i + 5, j), .35, own=(6, a, i, j))
        for j in range(NW):                                       # the mouth: the four arms start as one tube, under the crown
            m = math.floor(((a + .5) * math.pi / 2 + (j - 2) / 2 * math.pi / 4) / TAU * NM + .5)
            for q, k in ((m, 1), (m, 2), (m + 1, 2), (m - 1, 2)):
                add(aid(a, 0, j), bid(q, k), 2e-4)
    c = np.array(C)
    return c[:, :2].astype(np.int64), c[:, 2], c[:, 3], c[:, 4].astype(np.int64), c[:, 5], c[:, 6:].astype(np.int64)


T_ENDS, T_GIVE, T_MU, T_ME, T_FAR, T_OWN = _topology()
NQ = len(T_ENDS)


@njit(cache=True)
def _shuffle(rng, n):
    order = np.arange(n)
    for i in range(n - 1, 0, -1):
        j = int(math.floor(_ru(rng, 0, 0.0, 1.0) * (i + 1)))
        order[i], order[j] = order[j], order[i]
    return order


def grow(R: Rng) -> tuple:
    """One animal at rest: its points (NF, 3) about the middle of its rim, its links' lengths in _topology's order, and an order of the links by
    chance (a block uses one order for all its animals)."""
    X = np.zeros((NF, 3))
    p = [R.u(0, 7) for _ in range(4)]
    q0 = np.array(RQ)
    for m in range(NM):                                           # no bell is round: broad lobes, and eight notches in the rim
        th = m * TAU / NM
        lob = 1 + .04 * math.cos(th - p[0]) + .045 * math.cos(2 * th - p[1]) + .015 * math.cos(3 * th - p[2])
        no = 1 - .05 * abs(math.cos(4 * th)) ** 12
        q = q0 * lob * np.where(q0 > .8, 1 + (no - 1) * (q0 - .8) / .2, 1)
        X[m * NR:m * NR + NR] = np.stack([q * math.cos(th), q * math.sin(th), .42 * (1 - q0 ** 2.2)], -1)
    s = np.arange(NL) / (NL - 1)
    wid, length = np.zeros((NA, NL)), np.zeros((NA, NL, NW))
    for a in range(NA):
        t0 = (a + .5) * math.pi / 2
        L = LEN * R.u(.6, 1.3)
        ox, oy, wf = math.cos(t0), math.sin(t0), R.u(.7, 1.3)
        q1, q2, q3, frl = R.u(0, 7), R.u(0, 7), R.u(0, 7), R.u(.15, .6)
        rag = 1 + .35 * np.sin(5.3 * s + q1) + .3 * np.sin(11.7 * s + q2)
        wid[a] = .46 * np.sin(np.pi * np.clip(.12 + .8 * s, 0, 1)) ** .8 * wf * (.75 + .25 * rag)
        for i in range(NL):
            g = min(max(1 - i / 6, 0), 1)
            h, rm, o = g * g * (3 - 2 * g), .2 + .02 * i, .2 + .7 * s[i]
            for j in range(NW):
                q = (j - 2) / 2
                an, x, y = t0 + q * math.pi / 4, ox * o - oy * q * wid[a, i] * .5, oy * o + ox * q * wid[a, i] * .5
                if i < 6:                                         # (once for each point across, as the page has it)
                    wid[a, i] = wid[a, i] * (1 - h) + h * rm * math.pi / 2
                X[aid(a, i, j)] = x + (rm * math.cos(an) - x) * h + R.n(0, .004), y + (rm * math.sin(an) - y) * h + R.n(0, .004), .385 - L * s[i] + R.n(0, .004)
        across, side = np.abs(np.arange(NW) - 2) / 2, np.where(np.arange(NW) > 2, 2.2, 0)
        length[a] = L / (NL - 1) * (1 + frl * across ** 1.5 * (.3 + .7 * np.sin(3.1 * s))[:, None]
                                    * np.maximum(0, .5 + .5 * np.sin(7.1 * s[:, None] + q3 + side)) * rag[:, None])
    kind, a, i, j = T_OWN.T
    wide, along = wid[a, i] / (NW - 1), length[a, i, j]
    own = np.choose(np.maximum(kind, 0), [wide, 2 * wide * np.where(i < 6, .96, 1), .012 * i, along * .93, np.hypot(along, wide), 2 * along * .93, 5 * along * .93])
    apart = X[T_ENDS[:, 0]] - X[T_ENDS[:, 1]]
    return X, np.where(kind < 0, np.sqrt((apart ** 2).sum(1)) * T_FAR, own), _shuffle(R.a, NQ)


def _neighbours() -> np.ndarray:
    """The four points round each, for the way the sheet faces there, as places in X."""
    a = np.zeros((NF, 4), U)
    for m in range(NM):
        for r in range(NR):
            a[bid(m, r)] = bid(m + 1, r), bid(m - 1, r), bid(m, min(r + 1, NR - 1)), bid(m, max(r - 1, 0))
    for q in range(NA):
        for i in range(NL):
            for j in range(NW):
                a[aid(q, i, j)] = aid(q, min(i + 1, NL - 1), j), aid(q, max(i - 1, 0), j), aid(q, i, min(j + 1, NW - 1)), aid(q, i, max(j - 1, 0))
    return a * V3


ROUND = _neighbours()
ORDER = grow(Rng(50 * 7919 + 13))[2]                              # the order all blocks take the links in


def _links(order, h) -> Links:
    """The links in one order, for parts of a step h seconds long."""
    ends, bell = T_ENDS[order], np.flatnonzero(T_MU[order]).astype(U)
    mass = np.where(ends < NB, 1.0, LIGHT_ARM)                    # an arm's point is far lighter than the bell's
    return Links((ends[:, 0]).astype(U) * V3, (ends[:, 1]).astype(U) * V3, *mass.astype(F).T, (1 / (mass.sum(1) + T_GIVE[order] / h ** 2)).astype(F),
                 bell, T_MU[order][bell].astype(F), T_ME[order][bell].astype(U))


# ---------------------------------------------------------------- the beat: what an animal decides, once a beat
@part
def _unit(a, b, c):
    n = math.sqrt(a * a + b * b + c * c) + 1e-9
    return a / n, b / n, c / n


@part
def _three(w, at, l):
    """One animal's three numbers of w, as they are kept side by side."""
    return float(w[at + U(l)]), float(w[at + V1 + U(l)]), float(w[at + V2 + U(l)])


@fast
def _beat(st, l, others, me):
    """Animal l starts a beat: where it wants to go, how hard it works, which side squeezes how much, and when the next one comes.
    others: x, y, z (units) and size of every animal in the water; me: which of them it is."""
    sc, rng, X, aim, rv, mus, W = st.sc[:, l], st.rng, st.X, st.aim[:, l], st.rv[:, l], st.mus, st.walls[:, l]
    ax, c = _three(st.w, W_AX, l), _three(st.w, W_CX, l)
    sc[S_BEATS] += 1
    pm = _ru(rng, l, 0.0, float(NM))
    if sc[S_UP] > 0:                                              # the beat before fades out under the new one
        sc[S_OT0], sc[S_OUP], sc[S_ODN] = sc[S_T0], sc[S_UP], sc[S_DN]
        for m in range(NM):
            for k in range(2):
                mus[(m * 4 + 2 + k) * LANES + l] = mus[(m * 4 + k) * LANES + l]
    sc[S_T0] = sc[S_NEXT]
    size = sc[S_SIZE]
    x = ((c[0] + st.org[0, l]) * size, (c[1] + st.org[1, l]) * size, (c[2] + st.org[2, l]) * size)
    if sc[S_T] > sc[S_AIMT]:                                      # it goes one way for half a minute or more, then has another in mind
        n0 = _rn(rng, l)
        n1 = _rn(rng, l) * .7
        n2 = _rn(rng, l) * .8
        aim[0], aim[1], aim[2] = _unit(n0, n1, n2)
        sc[S_AIMT] = sc[S_T] + _ru(rng, l, 30.0, 80.0)
    a = np.array([aim[0], aim[1], aim[2]])
    back, g = 0.0, .9 * size                                      # back: how pressed for room it is, while it still points at a wall
    for q in range(3):
        for k in (0, 1) if q == 1 else (1, 0):
            d = 1.0 - 2 * k                                       # the way out of the wall
            p = _clip((2.4 - ((x[q] - W[2 * q + k]) * d - g)) / 2.4, 0.0, 1.5)
            if p == 0:
                continue
            if a[q] * d < .35:
                a[q] += d * min(1.5 * p, .35 - a[q] * d + p)
            if ax[q] * d < .2:
                back = max(back, p)
    for n in range(others.shape[0]):                              # it turns aside from one it is heading for
        if n == me:
            continue
        v0, v1, v2 = others[n, 0] - x[0], others[n, 1] - x[1], others[n, 2] - x[2]
        d = math.sqrt(v0 * v0 + v1 * v1 + v2 * v2) + 1e-6
        lim, f = 2.3 * (size + others[n, 3]), (v0 * ax[0] + v1 * ax[1] + v2 * ax[2]) / d
        if d < lim and f > .2:
            w = 1.6 * (1 - d / lim) * f
            a[0] -= w * (v0 / d - f * ax[0]) + .3 * w * v0 / d
            a[1] -= w * (v1 / d - f * ax[1]) + .3 * w * v1 / d
            a[2] -= w * (v2 / d - f * ax[2]) + .3 * w * v2 / d
    aim[0], aim[1], aim[2] = _unit(a[0], a[1], a[2])
    dt = ax[0] * aim[0] + ax[1] * aim[1] + ax[2] * aim[2]
    s0, s1, s2 = aim[0] - dt * ax[0], aim[1] - dt * ax[1], aim[2] - dt * ax[2]           # the side it turns to
    if dt > .3:
        sc[S_HASRV] = 0
    if dt < 0:                                                    # pointing away from where it wants to go, it still turns, to one side until it is round
        sl = math.sqrt(s0 * s0 + s1 * s1 + s2 * s2)
        if sl < .5:
            if sc[S_HASRV] == 0:
                n0 = _rn(rng, l)
                n1 = _rn(rng, l)
                n2 = _rn(rng, l)
                rv[0], rv[1], rv[2] = _unit(n0, n1, n2)
                sc[S_HASRV] = 1
            s0, s1, s2 = _unit(ax[1] * rv[2] - ax[2] * rv[1], ax[2] * rv[0] - ax[0] * rv[2], ax[0] * rv[1] - ax[1] * rv[0])
        else:
            s0, s1, s2 = s0 / sl, s1 / sl, s2 / sl
    # how hard it works: rested, it sets off; turning or needing room it sets off sooner; spent, it lets go and drifts
    need = _clip(.45 * (1 - dt) + .7 * back, 0.0, 1.0)
    run = sc[S_RUN] != 0
    if not run:
        sc[S_FUEL] = min(1.0, sc[S_FUEL] + (sc[S_T0] - sc[S_LAST]) / (REST * sc[S_FIT]))
        if sc[S_FUEL] > .45 - .3 * min(back, 1.0) and _ru(rng, l, 0.0, 1.0) < (SPARK + .5 * need) * max(sc[S_FUEL], .6 * min(back, 1.0)):
            run = True
    elif sc[S_FUEL] < STOP:
        run = False
    sc[S_RUN], sc[S_LAST] = 1.0 if run else 0.0, sc[S_T0]
    if run:
        sc[S_V] += (_clip(.6 + .5 * sc[S_FUEL] + .2 * need, 0.0, 1.0) - sc[S_V]) * .6
    else:
        sc[S_V] -= sc[S_V] * .8
    v = sc[S_V]
    worn, extra = (1 - sc[S_FUEL]) * (1 - v), 0.0
    if run:
        sc[S_FUEL] = max(0.0, sc[S_FUEL] - COST * _ru(rng, l, .6, 1.4) * (.4 + .6 * v))
        extra = .12 * v - (.18 if v < .75 else 0.0)
    A = .36 * (1.02 - SOFT * worn * worn + extra) * _ru(rng, l, .9, 1.08)
    at = np.empty((NM, 3))
    pc, best = pm, -9.0
    for m in range(NM):
        o = (m * NR + NR - 2) * 3 * LANES + l
        for k in range(3):
            at[m, k] = X[o + k * LANES] - c[k]
        q = at[m, 0] * s0 + at[m, 1] * s1 + at[m, 2] * s2
        if dt < .85 and q > best:
            best, pc = q, float(m)
    for m in range(NM):                                           # the inside of the turn squeezes first; the outside squeezes harder and pushes its own rim forward: it comes round
        n = math.sqrt(at[m, 0] ** 2 + at[m, 1] ** 2 + at[m, 2] ** 2) + 1e-9
        out = (at[m, 0] * s0 + at[m, 1] * s1 + at[m, 2] * s2) / n
        mus[(m * 4 + 1) * LANES + l] = .14 * abs((m - pc + NM * 1.5) % NM - NM / 2) / (NM / 2)
        mus[m * 4 * LANES + l] = A * _clip(1 + STEER * (1 + TURN * min(back, 1.5)) * out, .25, 1.75)
    p = sc[S_TEMPO]
    sc[S_UP] = .95 * p * (1 - QUICK * v) * _ru(rng, l, .92, 1.08)
    sc[S_DN] = 1.5 * p * (1 - SLACK * v) * _ru(rng, l, .92, 1.08)
    sc[S_JIT] = _clip(.17 * _rn(rng, l) - .3 * sc[S_JIT], -.4, .5)
    gap = (1 - v) * (1 - v) * p * (PAUSE + SPENT * worn * worn) * (1 + 1.6 * sc[S_JIT]) * sc[S_REST] / (1 + 1.5 * min(back, 1.5)) - OVER * v * sc[S_DN]
    sc[S_NEXT] = sc[S_T0] + sc[S_UP] + sc[S_DN] + gap


# ---------------------------------------------------------------- the water: the tank's, and the rolling rings
K0, K1, K2, K3, K4, K5 = F(1.3862944), F(.1119723), F(.0725296), F(.5), F(.1213478), F(.0288729)          # the two elliptic integrals of a ring of rolling water,
Q1, Q2, Q3, Q4 = F(.4630151), F(.1077812), F(.2452727), F(.0412496)                                       # by their usual short formulas
ITAU, FAR30 = F(1 / TAU), F(30)
N22, N14, N25, N04, N01, N07, INW, SWR = F(2.2), F(1 / 1.4), F(2.5), F(.4), F(1.4), F(.7), F(INWARD), F(SWIRL)


@part
def _near1(d):
    """How near a point is to a wall: 0 further than the water feels it, 1 a bell touching it."""
    return _clip((N22 - d) * N14, ZERO, N25)


@part
def _tank(x, y, z, w, l):
    """The tank's slow round, and the water at each wall leaning away from it: it does not go through."""
    hx, hz = w[W_HX + l], w[W_HZ + l]
    ex, ez = x / hx, z / hz
    e = np.sqrt(ex * ex + ez * ez) + EPS9
    s = SWR * min(ONE, N01 / (N04 + e))
    q, p = _near1(hx - abs(x)), _near1(hz - abs(z))
    u, v = _near1(y - w[W_NEAR + l]), _near1(w[W_FAR + l] - y)
    return s * hx * ez - (INW if x > ZERO else -INW) * q * q, INW * (u * u - v * v), -s * hz * ex - (INW if z > ZERO else -INW) * p * p


@part
def _drift(X, i, wv, lo, hi, out):
    """Adds to `out` the waves lo to hi of the tank's water at point i of X, for each lane."""
    for e in range(lo, hi):
        k = e * uSEVEN * V1
        for l in range(V1):
            s = _sin1(wv[k + l] * X[i + l] + wv[k + V1 + l] * X[i + V1 + l] + wv[k + V2 + l] * X[i + V2 + l] + wv[k + V3 + l])
            out[l] += wv[k + V3 + V1 + l] * s
            out[V1 + l] += wv[k + V3 + V2 + l] * s
            out[V2 + l] += wv[k + V3 + V3 + l] * s


@part
def _ring(R, k, X, i, out):
    """Adds to `out` what ring k of R makes the water do at point i of X."""
    for l in range(V1):
        a0, a1, a2, A, G, e = R[k + V3 + l], R[k + V3 + V1 + l], R[k + V3 + V2 + l], R[k + V3 + V3 + l], R[k + V3 + V3 + V1 + l], R[k + V3 + V3 + V2 + l]
        dx, dy, dz = X[i + l] - R[k + l], X[i + V1 + l] - R[k + V1 + l], X[i + V2 + l] - R[k + V2 + l]
        h = dx * a0 + dy * a1 + dz * a2
        px, py, pz = dx - h * a0, dy - h * a1, dz - h * a2
        r = np.sqrt(px * px + py * py + pz * pz) + EPS6
        h2 = h * h + e * e
        A2, B2 = (r + A) * (r + A) + h2, (r - A) * (r - A) + h2
        m = B2 / A2
        L = _log(m)
        c = G * ITAU / np.sqrt(A2)
        c = ZERO if A2 > FAR30 * A * A else c
        K = K0 + m * (K1 + m * K2) - (K3 + m * (K4 + m * K5)) * L
        E = (ONE + m * (Q1 + m * Q2) - m * (Q3 + m * Q4) * L) / B2
        al = c * (K + (A * A - r * r - h2) * E)
        ou = c * h / (r * r) * ((r * r + A * A + h2) * E - K)
        out[l] += al * a0 + ou * px
        out[V1 + l] += al * a1 + ou * py
        out[V2 + l] += al * a2 + ou * pz


@part
def _hoop(A, zc, e, r, z):
    """A ring of strength 1 about the animal's own axis: (outward, crown-ward) speed at r, z."""
    h = z - zc
    h2 = h * h + e * e
    A2, B2 = (r + A) * (r + A) + h2, (r - A) * (r - A) + h2
    m = B2 / A2
    L, c = _log(m), ITAU / np.sqrt(A2)
    K = K0 + m * (K1 + m * K2) - (K3 + m * (K4 + m * K5)) * L
    E = (ONE + m * (Q1 + m * Q2) - m * (Q3 + m * Q4) * L) / B2
    return c * h / (r + EPS6) * ((r * r + A * A + h2) * E - K), c * (K + (A * A - r * r - h2) * E)


# ---------------------------------------------------------------- the rim threads
# Each is a limp line: every point goes with the water where it is, its root is the rim, and tension alone keeps its length (it slips lengthwise
# four times more easily than sideways, and a link that is short simply goes slack). So a thread lies along the path its root has taken through
# the water. The water there: the tank's, and what the moving bell wall makes (NR bound rings, solved each step so that no water crosses the
# wall), and the ring fed at the rim while it closes and the one fed while it opens.
@fast
def _solve(M, b, n):
    for i in range(n):
        p = i
        for k in range(i + 1, n):
            if abs(M[k, i]) > abs(M[p, i]):
                p = k
        if p != i:
            for j in range(n):
                M[i, j], M[p, j] = M[p, j], M[i, j]
            b[i], b[p] = b[p], b[i]
        for k in range(i + 1, n):
            q = M[k, i] / M[i, i]
            for j in range(i, n):
                M[k, j] -= q * M[i, j]
            b[k] -= q * b[i]
    for i in range(n - 1, -1, -1):
        for j in range(i + 1, n):
            b[i] -= M[i, j] * b[j]
        b[i] /= M[i, i]


@fast
def _bound(T, free, nfree, fed, usefed, uselast, O, a, M, b):
    """How strong the ring at each of the bell's rings must be for no water to cross the wall. uselast: the fed ring stands in for the last."""
    for p in range(NR):
        r0, z0, u0, w0 = (T[p - 1, 0], T[p - 1, 1], T[p - 1, 2], T[p - 1, 3]) if p else (F(0), T[0, 1], F(0), T[0, 3])
        tr, tz = T[p, 0] - r0, T[p, 1] - z0
        n = np.sqrt(tr * tr + tz * tz) + EPS9
        nx, nz, r, z = -tz / n, tr / n, (T[p, 0] + r0) * HALF, (T[p, 1] + z0) * HALF
        u = w = F(0)
        for i in range(nfree):
            q = free[i]
            zc = (q[0] - O[0]) * a[0] + (q[1] - O[1]) * a[1] + (q[2] - O[2]) * a[2]
            s = (q[3] * a[0] + q[4] * a[1] + q[5] * a[2]) * q[R_G]
            g0, g1 = _hoop(q[R_R], zc, q[R_E], r, z)
            u += s * g0
            w += s * g1
        if usefed:
            g0, g1 = _hoop(fed[F_R], fed[F_Z], fed[F_E], r, z)
            u += fed[F_G] * g0
            w += fed[F_G] * g1
        b[p] = ((T[p, 2] + u0) * HALF - u) * nx + ((T[p, 3] + w0) * HALF - w) * nz
        for q in range(NR):
            if uselast and q == NR - 1:
                g0, g1 = _hoop(fed[F_R], fed[F_Z], fed[F_E], r, z)
            else:
                g0, g1 = _hoop(T[q, 0], T[q, 1], F(T_EB), r, z)
            M[p, q] = g0 * nx + g1 * nz
    _solve(M, b, NR)


@fast
def _shed(sc, free, fed, O, a):
    """The ring fed at the rim lets go and rolls away by itself."""
    if sc[S_HASFED] and abs(fed[F_G]) > .004:
        n = int(sc[S_NFREE])
        for r in range(min(n, RINGS - 1), 0, -1):
            free[r] = free[r - 1]
        for k in range(3):
            free[0, k], free[0, 3 + k] = O[k] + fed[F_Z] * a[k], a[k]
        free[0, R_R], free[0, R_E], free[0, R_G], free[0, R_AGE], free[0, R_ON] = fed[F_R], fed[F_E], fed[F_G], 0, 0
        sc[S_NFREE] = min(n + 1, RINGS)


@fast
def _rim(st, l, dt):
    """Animal l's bound rings and the rings at its rim, for this step."""
    sc, w, u = st.sc[:, l], st.w, int(l)
    T, O, a, tw = np.empty((NR, 4), F), np.empty(3, F), np.empty(3, F), np.empty(3, F)
    M, b = np.empty((NR, NR), F), np.empty(NR, F)
    free, fed, B = np.empty((RINGS, NRG), F), st.fed[l], st.B
    for q in range(NR):
        for k in range(4):
            T[q, k] = st.Rk[(q * 4 + k) * LANES + u]
    for k in range(3):
        O[k], a[k], tw[k] = w[W_ORX + U(k * LANES + u)], w[W_SAX + U(k * LANES + u)], w[W_TWX + U(k * LANES + u)]
    for i in range(RINGS):
        for k in range(NRG):
            free[i, k] = st.free[(i * NRG + k) * LANES + u]
    R9, Z9, opening = T[NR - 1, 0], T[NR - 1, 1], T[NR - 1, 2]
    shuts, opens = opening < -.03 and sc[S_PUSH] > .005, opening > .03
    if shuts and not (sc[S_HASFED] and fed[F_S] < 0):
        _shed(sc, free, fed, O, a)
        fed[:] = 0
        fed[F_S], sc[S_HASFED] = -1, 1
    if opens and not (sc[S_HASFED] and fed[F_S] > 0):
        if sc[S_HASFED]:
            sc[S_LASTC] = max(.04, abs(fed[F_G]))
        _shed(sc, free, fed, O, a)
        fed[:] = 0
        fed[F_S], sc[S_HASFED] = 1, 1
    has, nfree = sc[S_HASFED] != 0, int(sc[S_NFREE])
    if has:
        fed[F_AGE] += dt
        x = min(fed[F_AGE] / (.5 if fed[F_S] < 0 else .8), 1.0)
        g = x * x * (3 - 2 * x)
        fed[F_R], fed[F_Z], fed[F_E] = R9 * (1 + .2 * g if fed[F_S] < 0 else 1 - .36 * g), Z9 - .08 * g, .05 + (T_EW - .05) * g
        cap = T_CAP if fed[F_S] < 0 else 1.12 * sc[S_LASTC]
        if shuts or opens:
            _bound(T, free, nfree, fed, False, True, O, a, M, b)
            G = _clip(T_C * b[NR - 1], -cap, cap)
            if G * fed[F_S] > 0 and abs(G) > abs(fed[F_G]):
                fed[F_G] += (G - fed[F_G]) * min(1.0, dt / .08)
        else:
            fed[F_G] *= math.exp(-dt / 4.6)
    _bound(T, free, nfree, fed, has, False, O, a, M, b)
    q_ = 1 - math.exp(-dt / T_TB)
    for k in range(NR):
        B[k * LANES + u] += (b[k] - B[k * LANES + u]) * q_
    for i in range(nfree):
        q = free[i]
        z = (q[0] - O[0]) * a[0] + (q[1] - O[1]) * a[1] + (q[2] - O[2]) * a[2]
        ur = uz = F(0)
        for k in range(NR):
            g0, g1 = _hoop(T[k, 0], T[k, 1], F(T_EB), q[R_R], z)
            ur += B[k * LANES + u] * g0
            uz += B[k * LANES + u] * g1
        if has:
            g0, g1 = _hoop(fed[F_R], fed[F_Z], fed[F_E], q[R_R], z)
            ur += fed[F_G] * g0
            uz += fed[F_G] * g1
        v = q[R_G] / (4 * math.pi * q[R_R]) * (math.log(8 * q[R_R] / q[R_E]) - .25)
        for k in range(3):
            q[k] += dt * (uz * a[k] + v * q[3 + k] + tw[k])
        q[R_R] = _clip(q[R_R] + dt * ur, .1, 1.6)
        q[R_AGE] += dt
        q[R_E] += dt * .03
        q[R_G] *= math.exp(-dt * (.22 + .3 * q[R_AGE]))
    while nfree > 0 and free[nfree - 1, R_AGE] > 6:
        nfree -= 1
    sc[S_NFREE] = nfree
    for i in range(RINGS):
        if i >= nfree:                                            # a place without a ring: no strength, and nothing to divide by
            free[i, R_G], free[i, R_R], free[i, R_E] = 0, .5, .2
        for k in range(NRG):
            st.free[(i * NRG + k) * LANES + u] = free[i, k]
    w[W_R9 + U(u)], w[W_Z9 + U(u)] = R9, Z9
    w[W_FEDR + U(u)], w[W_FEDZ + U(u)], w[W_FEDG + U(u)] = (fed[F_R], fed[F_Z], fed[F_G]) if has else (F(.5), F(0), F(0))
    w[W_FEDE + U(u)] = max(fed[F_E], T_FE)


uRk = U(4) * V1
TEV, TBS = F(T_EV), F(T_BS)


@fast
def _threads(st, dt, fr, first):
    """The rim threads, one step. fr: the step's number (a third of their points see the tank's water anew each step)."""
    X, V, Wt, w, S, Rk, B, C, Cp, free = st.X, st.V, st.Wt, st.w, st.S, st.Rk, st.B, st.C, st.Cp, st.free
    last, crown, third = uNR - U1, U0, uNR - U3
    h, inm = F(dt), F(1 / NM)
    for l in range(V1):
        w[W_TWX + l], w[W_TWY + l], w[W_TWZ + l] = Wt[l], Wt[V1 + l], Wt[V2 + l]
    for l in range(V3):
        w[W_ORX + l] = w[W_SAX + l] = ZERO
    for m in range(uNM):
        i9, i0, i7 = (m * uNR + last) * V3, (m * uNR + crown) * V3, (m * uNR + third) * V3
        for l in range(V3):
            w[W_ORX + l] += X[i9 + l] * inm
            w[W_SAX + l] += X[i0 + l] - X[i7 + l]
    for l in range(V1):
        n = ONE / np.sqrt(w[W_SAX + l] * w[W_SAX + l] + w[W_SAY + l] * w[W_SAY + l] + w[W_SAZ + l] * w[W_SAZ + l])
        w[W_SAX + l] *= n
        w[W_SAY + l] *= n
        w[W_SAZ + l] *= n
    Rk[:] = 0
    for q in range(uNR):                                          # the bell as rings about its axis: how wide, how high, how fast out and up
        k = q * uRk
        for m in range(uNM):
            i = (m * uNR + q) * V3
            for l in range(V1):
                a0, a1, a2 = w[W_SAX + l], w[W_SAY + l], w[W_SAZ + l]
                x, y, z = X[i + l] - w[W_ORX + l], X[i + V1 + l] - w[W_ORY + l], X[i + V2 + l] - w[W_ORZ + l]
                hh = x * a0 + y * a1 + z * a2
                px, py, pz = x - hh * a0, y - hh * a1, z - hh * a2
                r = np.sqrt(px * px + py * py + pz * pz) + EPS9
                vx, vy, vz = V[i + l] - w[W_TWX + l], V[i + V1 + l] - w[W_TWY + l], V[i + V2 + l] - w[W_TWZ + l]
                Rk[k + l] += r * inm
                Rk[k + V1 + l] += hh * inm
                Rk[k + V2 + l] += (vx * px + vy * py + vz * pz) / r * inm
                Rk[k + V3 + l] += (vx * a0 + vy * a1 + vz * a2) * inm
    if first:                                                     # they begin hanging straight along the axis
        for s in range(uNM):
            for i in range(uNP):
                o, root = (s * uNP + i) * V3, (s * uNR + last) * V3
                along = F(i) / F(NT)
                for l in range(V1):
                    n = st.thL[s * V1 + l] * along
                    S[o + l] = X[root + l] - w[W_AX + l] * n
                    S[o + V1 + l] = X[root + V1 + l] - w[W_AY + l] * n
                    S[o + V2 + l] = X[root + V2 + l] - w[W_AZ + l] * n
    for l in range(LANES):
        _rim(st, l, dt)
    nfree = 0
    for l in range(LANES):
        nfree = max(nfree, int(st.sc[S_NFREE, l]))
    wv, u, now, q, ro = st.waves, np.empty(3 * LANES, F), np.empty(3 * LANES, F), np.empty(6 * LANES, F), np.empty(2 * LANES, F)
    many = 3 * (NP + 1) * LANES
    t, p, D, UU = np.zeros(many, F), np.zeros(many, F), np.zeros(many, F), np.zeros(many, F)
    b, lam, sk, cc = np.zeros(many, F), np.zeros(many, F), np.zeros(many, F), np.zeros(many, F)
    for s in range(uNM):
        root = (s * uNR + last) * V3
        for l in range(V1):                                       # its root's own place about the axis
            x, y, z = X[root + l] - w[W_ORX + l], X[root + V1 + l] - w[W_ORY + l], X[root + V2 + l] - w[W_ORZ + l]
            zz = x * w[W_SAX + l] + y * w[W_SAY + l] + z * w[W_SAZ + l]
            x, y, z = x - zz * w[W_SAX + l], y - zz * w[W_SAY + l], z - zz * w[W_SAZ + l]
            ro[l] = w[W_R9 + l] / np.sqrt(x * x + y * y + z * z)
            ro[V1 + l] = w[W_Z9 + l] - zz
        for i in range(U1, uNP):
            o = (s * uNP + i) * V3
            for l in range(V1):
                a0, a1, a2 = w[W_SAX + l], w[W_SAY + l], w[W_SAZ + l]
                x, y, z = S[o + l] - w[W_ORX + l], S[o + V1 + l] - w[W_ORY + l], S[o + V2 + l] - w[W_ORZ + l]
                hh = x * a0 + y * a1 + z * a2
                px, py, pz = x - hh * a0, y - hh * a1, z - hh * a2
                r = np.sqrt(px * px + py * py + pz * pz) + EPS9
                q[l], q[V1 + l], q[V2 + l], q[V3 + l], q[V3 + V1 + l] = px / r, py / r, pz / r, r * ro[l], hh + ro[V1 + l]
                u0, u1 = _hoop(w[W_FEDR + l], w[W_FEDZ + l], w[W_FEDE + l], q[V3 + l], q[V3 + V1 + l])
                now[l], now[V1 + l] = u0 * w[W_FEDG + l], u1 * w[W_FEDG + l]
            for k in range(uNR):
                kk, kb = k * uRk, k * V1
                for l in range(V1):
                    u0, u1 = _hoop(Rk[kk + l], Rk[kk + V1 + l], TEV, q[V3 + l], q[V3 + V1 + l])
                    now[l] += u0 * B[kb + l]
                    now[V1 + l] += u1 * B[kb + l]
            for l in range(V1):
                u[l] = now[l] * q[l] + now[V1 + l] * w[W_SAX + l]
                u[V1 + l] = now[l] * q[V1 + l] + now[V1 + l] * w[W_SAY + l]
                u[V2 + l] = now[l] * q[V2 + l] + now[V1 + l] * w[W_SAZ + l]
            for k in range(nfree):
                _ring(free, U(k * NRG * LANES), S, o, u)
            ph = (int(s) + int(i) + fr) % 3
            if first or ph == 0:                                  # the tank's own water, seen every third step and drawn as a line between
                for l in range(V3):
                    now[l] = ZERO
                _drift(S, o, wv, uSLOW, uWAVES, now)
                for l in range(V1):
                    f = w[W_HEM + l]
                    now[l] *= f
                    now[V1 + l] *= f
                    now[V2 + l] *= f
                _drift(S, o, wv, U0, uSLOW, now)
                for l in range(V1):
                    sz, iz = w[W_SIZE + l], w[W_ISIZE + l]
                    t0, t1, t2 = _tank(S[o + l] * sz + w[W_WX + l], S[o + V1 + l] * sz + w[W_WY + l], S[o + V2 + l] * sz + w[W_WZ + l], w, l)
                    now[l] += t0 * iz
                    now[V1 + l] += t1 * iz
                    now[V2 + l] += t2 * iz
                for l in range(V3):
                    Cp[o + l] = now[l] if first else C[o + l]
                    C[o + l] = now[l]
            g = F(ph + 1) * THIRD
            for l in range(V3):
                S[o + l] += h * (TBS * u[l] + Cp[o + l] + (C[o + l] - Cp[o + l]) * g)
        o = s * uNP * V3
        for l in range(V3):
            S[o + l] = X[root + l]
        _hold(S, o, st.thL, s * V1, dt, t, p, D, UU, b, lam, sk, cc)
    _inside(S, uNM * uNP, w)


RM1, SOFTL, TWENTY, MFOUR = F(T_RATIO - 1), F(T_SOFT), F(20), F(-4)


@part
def _hold(S, o, L, ol, dt, t, p, D, UU, b, lam, sk, cc):
    """A thread's length, by tension only: links that are short go slack. One line of equations along the thread, solved for all lanes at once."""
    n, inp = uNP, F(1 / NT)
    kap = F(T_RATIO / (T_KAP * dt))
    for l in range(V3):
        t[n * V3 + l] = ZERO                                      # beyond its tip there is nothing to pull
    for _ in range(2):
        for i in range(U1, n):
            a, k, kk = o + i * V3, i * V3, i * V1
            for l in range(V1):
                x, y, z = S[a + l] - S[a - V3 + l], S[a + V1 + l] - S[a - V2 + l], S[a + V2 + l] - S[a - V1 + l]
                d = np.sqrt(x * x + y * y + z * z) + EPS9
                iv = ONE / d
                t[k + l], t[k + V1 + l], t[k + V2 + l], t[l] = x * iv, y * iv, z * iv, d          # (row 0 of t is nobody's: the length for a moment)
            for l in range(V1):
                le, d = L[ol + l] * inp, t[l]
                sw = SOFTL * le
                se = (d - le) / sw
                give = sw * _log(ONE + _exp(min(se, TWENTY)))
                give = d - le if se > TWENTY else give
                slack = d - HALF * le if d < HALF * le else d - le
                b[kk + l] = give if se > MFOUR else slack
                sk[kk + l] = ONE if se > MFOUR else (-ONE if d < HALF * le else ZERO)
        for i in range(U1, n):
            k, j = i * V3, (i + U1 if i + U1 < n else i) * V3
            for l in range(V1):
                x, y, z = t[k + l] + t[j + l], t[k + V1 + l] + t[j + V1 + l], t[k + V2 + l] + t[j + V2 + l]
                iv = ONE / (np.sqrt(x * x + y * y + z * z) + EPS9)
                p[k + l], p[k + V1 + l], p[k + V2 + l] = x * iv, y * iv, z * iv
        for i in range(U1, n):
            k, kk = i * V3, i * V1
            for l in range(V1):
                q = t[k + l] * p[k + l] + t[k + V1 + l] * p[k + V1 + l] + t[k + V2 + l] * p[k + V2 + l]
                le = L[ol + l] * inp
                D[kk + l] = ONE + RM1 * q * q + le * le * kap
                cc[kk + l] = q
            if i > U1:
                g = k - V3
                for l in range(V1):
                    q = t[k + l] * p[g + l] + t[k + V1 + l] * p[g + V1 + l] + t[k + V2 + l] * p[g + V2 + l]
                    D[kk + l] += ONE + RM1 * q * q
            if i + U1 < n:
                g = k + V3
                for l in range(V1):
                    tt = t[k + l] * t[g + l] + t[k + V1 + l] * t[g + V1 + l] + t[k + V2 + l] * t[g + V2 + l]
                    pt = p[k + l] * t[g + l] + p[k + V1 + l] * t[g + V1 + l] + p[k + V2 + l] * t[g + V2 + l]
                    UU[kk + l] = -(tt + RM1 * cc[kk + l] * pt)
        for _again in range(3):
            for l in range(V1):
                cc[l] = lam[l] = sk[l] = UU[l] = ZERO
                sk[n * V1 + l] = lam[n * V1 + l] = ZERO
            for i in range(U1, n):
                kk = i * V1
                kp, kn = kk - V1, kk + V1
                for l in range(V1):
                    on = sk[kk + l] != ZERO
                    lo = UU[kp + l] if on and sk[kp + l] != ZERO else ZERO
                    up = UU[kk + l] if on and sk[kn + l] != ZERO else ZERO
                    m = ONE / ((D[kk + l] if on else ONE) - lo * cc[kp + l])
                    cc[kk + l] = up * m
                    lam[kk + l] = ((b[kk + l] if on else ZERO) - lo * lam[kp + l]) * m
            for r in range(U1, n - U1):                           # and back up the thread
                kk = (n - U1 - r) * V1
                kn = kk + V1
                for l in range(V1):
                    lam[kk + l] -= cc[kk + l] * lam[kn + l]
            bad = ZERO
            for i in range(V1, n * V1):
                wrong = sk[i] * lam[i] < ZERO
                bad += ONE if wrong else ZERO
                sk[i] = ZERO if wrong else sk[i]
            if bad == ZERO:
                break
        for i in range(U1, n):
            a, k, kk = o + i * V3, i * V3, i * V1
            g, kn = k + V3, kk + V1
            for l in range(V1):
                l0, l1 = lam[kk + l], lam[kn + l]
                x = l1 * t[g + l] - l0 * t[k + l]
                y = l1 * t[g + V1 + l] - l0 * t[k + V1 + l]
                z = l1 * t[g + V2 + l] - l0 * t[k + V2 + l]
                q = RM1 * (x * p[k + l] + y * p[k + V1 + l] + z * p[k + V2 + l])
                S[a + l] += x + q * p[k + l]
                S[a + V1 + l] += y + q * p[k + V1 + l]
                S[a + V2 + l] += z + q * p[k + V2 + l]


# ---------------------------------------------------------------- one step
uRR, uSQ = uNR - U2, U(NQ)                                        # the ring whose width is the opening
THIN, NB_1 = F(1 / NM), F(1 / NB)
CARRY_1, QUARTER = F(1 / CARRY), F(.25)


@part
def _water_at(X, i, wv, w, rough, out):
    """The tank's own water at point i of X (bell radii a second); rough: a row of w, how much of the small stuff there is, or none."""
    for l in range(V3):
        out[l] = ZERO
    if rough:
        _drift(X, i, wv, uSLOW, uWAVES, out)
        for l in range(V1):
            dx, dy, dz = X[i + l] - w[W_CX + l], X[i + V1 + l] - w[W_CY + l], X[i + V2 + l] - w[W_CZ + l]
            f = F(STILL) + w[W_WAKE + l] * min(ONE, np.sqrt(dx * dx + dy * dy + dz * dz) * N07)
            out[l] *= f
            out[V1 + l] *= f
            out[V2 + l] *= f
    _drift(X, i, wv, U0, uSLOW, out)
    for l in range(V1):
        s, n = w[W_SIZE + l], w[W_ISIZE + l]
        x, y, z = _tank(X[i + l] * s + w[W_WX + l], X[i + V1 + l] * s + w[W_WY + l], X[i + V2 + l] * s + w[W_WZ + l], w, l)
        out[l] += x * n
        out[V1 + l] += y * n
        out[V2 + l] += z * n


@part
def _squeeze(t, up, dn):
    """The muscle through a beat: 0 before it, 1 where it is shut, 0 after."""
    s = _quarter(_clip(t / up if t < up else ONE - (t - up) / dn, ZERO, ONE))
    return s * s


@fast
def _muscle(st, dt):
    """How hard each piece of the bell's ring muscle pulls now: this beat's wave and the end of the last one's, smoothed."""
    sc, w, mus, act = st.sc, st.w, st.mus, st.act
    for l in range(LANES):
        u, t = U(l), sc[S_T, l]
        w[W_TA + u], w[W_UP + u], w[W_DN + u], w[W_LEN + u] = t - sc[S_T0, l], sc[S_UP, l], sc[S_DN, l], sc[S_UP, l] + sc[S_DN, l]
        w[W_TB + u], w[W_OUP + u], w[W_ODN + u], w[W_OLEN + u] = t - sc[S_OT0, l], sc[S_OUP, l], sc[S_ODN, l], sc[S_OUP, l] + sc[S_ODN, l]
        w[W_POW + u], w[W_F + u] = 1.06 * sc[S_POWER, l], 1 - math.exp(-dt / (.075 * sc[S_TEMPO, l]))
    most = F(.56)
    for m in range(uNM):
        k = m * U4 * V1
        for q in range(uNR):
            o, lag = (m * uNR + q) * V2, LAG[q]
            for l in range(V1):
                x = mus[k + l] * _squeeze(w[W_TA + l] - mus[k + V1 + l] - lag * w[W_LEN + l], w[W_UP + l], w[W_DN + l])
                y = mus[k + V2 + l] * _squeeze(w[W_TB + l] - mus[k + V3 + l] - lag * w[W_OLEN + l], w[W_OUP + l], w[W_ODN + l])
                x *= x
                y *= y
                x = min(most, w[W_POW + l] * np.sqrt(np.sqrt(x * x + y * y)))
                a = act[o + V1 + l]
                a += (x - a) * w[W_F + l]
                act[o + V1 + l] = a
                act[o + l] += (a - act[o + l]) * w[W_F + l]


@fast
def _shape(st, dt):
    """The bell as it now is: its middle, axis and opening; and the push of every piece of it on the water it sweeps through."""
    X, V, Uw, Fo, w = st.X, st.V, st.U, st.F, st.w
    for l in range(V3):
        w[W_CX + l] = w[W_AX + l] = w[W_OX + l] = w[W_DX + l] = w[W_SX + l] = ZERO
    for l in range(V1):
        w[W_WIDE + l] = ZERO
    for p in range(uNB):
        i = p * V3
        for l in range(V3):
            w[W_CX + l] += X[i + l]
    for m in range(uNM):
        i, j, k = m * uNR * V3, (m * uNR + uNR - U3) * V3, (m * uNR + uRR) * V3
        for l in range(V3):
            w[W_AX + l] += X[i + l] - X[j + l]
            w[W_OX + l] += X[k + l]
    for l in range(V3):
        w[W_CX + l] *= NB_1
        w[W_OX + l] *= THIN
    for l in range(V1):
        n = ONE / (np.sqrt(w[W_AX + l] * w[W_AX + l] + w[W_AY + l] * w[W_AY + l] + w[W_AZ + l] * w[W_AZ + l]) + EPS9)
        w[W_AX + l] *= n
        w[W_AY + l] *= n
        w[W_AZ + l] *= n
    for m in range(uNM):
        i, j, k = (m * uNR + uRR) * V3, ((m + U1 if m + U1 < uNM else U0) * uNR + uRR) * V3, (m * uNR + uRR) * V2
        for l in range(V1):
            x1, y1, z1 = X[i + l] - w[W_OX + l], X[i + V1 + l] - w[W_OY + l], X[i + V2 + l] - w[W_OZ + l]
            x2, y2, z2 = X[j + l] - w[W_OX + l], X[j + V1 + l] - w[W_OY + l], X[j + V2 + l] - w[W_OZ + l]
            w[W_DX + l] += y1 * z2 - z1 * y2                      # twice the opening's area, as an arrow
            w[W_DY + l] += z1 * x2 - x1 * z2
            w[W_DZ + l] += x1 * y2 - y1 * x2
            n = np.sqrt(x1 * x1 + y1 * y1 + z1 * z1)
            w[W_WIDE + l] += n * THIN
            a = st.act[k + l] / (n + EPS9) * THIN                 # which side pulls in harder
            w[W_SX + l] += x1 * a
            w[W_SY + l] += y1 * a
            w[W_SZ + l] += z1 * a
    row, most = F(ROW * NB / GEL), F(.5 / dt)
    for l in range(V3):
        w[W_SUMX + l] = ZERO
    for p in range(uNB):
        o, r = p * V3, p % uNR
        weight = F(-.25) if r < uRR else F(-.125) if r == uRR else ZERO
        a, b, e, f = ROUND[p, 0], ROUND[p, 1], ROUND[p, 2], ROUND[p, 3]
        for l in range(V1):
            x1, y1, z1 = X[a + l] - X[b + l], X[a + V1 + l] - X[b + V1 + l], X[a + V2 + l] - X[b + V2 + l]
            x2, y2, z2 = X[e + l] - X[f + l], X[e + V1 + l] - X[f + V1 + l], X[e + V2 + l] - X[f + V2 + l]
            fx, fy, fz = weight * (y1 * z2 - z1 * y2), weight * (z1 * x2 - x1 * z2), weight * (x1 * y2 - y1 * x2)
            A = np.sqrt(fx * fx + fy * fy + fz * fz) + EPS9
            n = ONE / A
            fx, fy, fz = fx * n, fy * n, fz * n
            v = (V[o + l] - Uw[o + l]) * fx + (V[o + V1 + l] - Uw[o + V1 + l]) * fy + (V[o + V2 + l] - Uw[o + V2 + l]) * fz
            q = -min(row * A * abs(v), most) * v
            Fo[o + l], Fo[o + V1 + l], Fo[o + V2 + l] = q * fx, q * fy, q * fz
        for l in range(V3):
            w[W_SUMX + l] += Fo[o + l]


@fast
def _wake(st, l, dt, others, me):
    """What animal l's beat gives the water, and what that does to the animal: its rings, the water that goes with it, its turning."""
    sc, w, R, u = st.sc[:, l], st.w, st.rings, U(l)
    a, o, vb, wb, d, s, c = _three(w, W_AX, l), _three(w, W_OX, l), np.array(_three(w, W_VX, l)), np.array(_three(w, W_RX, l)), _three(w, W_DX, l), _three(w, W_SX, l), _three(w, W_CX, l)
    t, wide, size, tempo = _three(w, W_SUMX, l), float(w[W_WIDE + u]), sc[S_SIZE], sc[S_TEMPO]
    push = sc[S_PUSH] + ((t[0] * a[0] + t[1] * a[1] + t[2] * a[2]) * GEL / NB - sc[S_PUSH]) * (1 - math.exp(-dt / .07))
    closing = wide < sc[S_W1] - .02 * dt
    sc[S_PUSH], sc[S_W1], sc[S_OPEN] = push, wide, wide
    # closing throws a ring of rolling water off the rim and leaves it behind; opening winds up another, turning the other way, under the bell,
    # and that one goes on pushing through the pause
    q = np.empty((RINGS + 1, NRG))
    for i in range(RINGS + 1):
        for k in range(NRG):
            q[i, k] = R[(i * NRG + k) * LANES + l]
    n, held, area = int(sc[S_NRING]), q[RINGS], math.pi * wide * wide
    if closing and push > .01:
        if n == 0 or q[0, R_ON] == 0:
            for r in range(min(n, RINGS - 1), 0, -1):
                q[r] = q[r - 1]
            n = min(n + 1, RINGS)
            for k in range(3):
                q[0, k] = o[k]
            q[0, R_R], q[0, R_G], q[0, R_E], q[0, R_ON], q[0, R_AGE] = wide, 0, .24, 1, 0
        q[0, R_G] = min(q[0, R_G] + dt * SHED * push / area, .7)
        q[0, R_R] += (wide * 1.02 - q[0, R_R]) * min(1.0, dt * 6)
        for k in range(3):
            q[0, k] += (o[k] - .10 * a[k] - q[0, k]) * min(1.0, dt * 8)
            q[0, 3 + k] = -a[k]
        held[R_G] *= math.exp(-dt * 5)
    else:
        if n:
            q[0, R_ON] = 0
        held[R_G] = min(.3, (held[R_G] + dt * HOLD * max(0.0, -push) / area * 3) * math.exp(-dt / (1.1 * tempo)))
    held[R_R] = wide * .62
    for k in range(3):
        held[k], held[3 + k] = o[k] + .02 * a[k], a[k]
    for i in range(n):
        if q[i, R_ON] == 0:
            q[i, R_AGE] += dt
            v = q[i, R_G] / (4 * math.pi * q[i, R_R]) * (math.log(8 * q[i, R_R] / q[i, R_E]) - .25)
            for k in range(3):
                q[i, k] += dt * v * q[i, 3 + k]
            q[i, R_R] += dt * .03
            q[i, R_E] += dt * .03
            q[i, R_G] *= math.exp(-dt * (.22 + .3 * q[i, R_AGE]))
    while n > 0 and q[n - 1, R_AGE] > 9:
        n -= 1
    sc[S_NRING] = n
    for i in range(RINGS + 1):
        if n <= i < RINGS:                                        # a place without a ring: no strength, and nothing to divide by
            q[i, R_G], q[i, R_R], q[i, R_E] = 0, .5, .2
        for k in range(NRG):
            R[(i * NRG + k) * LANES + l] = q[i, k]
    w[W_RIDE + u] = RIDE * held[R_G] / GEL
    # the water that must move with the bell grows with its width: opening again shares the same motion among more water, and it slows
    mw, iw = WATER * (wide / .8) ** 3, SPIN * (wide / .8) ** 5
    if sc[S_MW]:
        vb *= sc[S_MW] / mw
        wb *= sc[S_MW] / mw
    sc[S_MW] = mw
    sp = math.sqrt(vb[0] ** 2 + vb[1] ** 2 + vb[2] ** 2)
    Ap = .5 * math.sqrt(d[0] ** 2 + d[1] ** 2 + d[2] ** 2) + 1e-6
    sc[S_SP] += (min(sp, 1.3) - sc[S_SP]) * min(1.0, dt * 1.5)
    vb *= math.exp(-dt * (DRAG0 + .5 * DRAG * Ap * sp / mw)) * min(1.0, 1.3 / (sp + 1e-9))
    wb *= math.exp(-dt * .5) * min(1.0, 1.2 / (math.sqrt(wb[0] ** 2 + wb[1] ** 2 + wb[2] ** 2) + 1e-9))
    wb[0] += dt * .001 * a[1]                                     # the arms hang: it rights itself, very slowly
    wb[1] -= dt * .001 * a[0]
    f = dt * BEND * max(0.0, push) / iw                           # the side that pulls in harder bends the outgoing water, and that turns the animal
    wb[0] += f * (a[1] * s[2] - a[2] * s[1])
    wb[1] += f * (a[2] * s[0] - a[0] * s[2])
    wb[2] += f * (a[0] * s[1] - a[1] * s[0])
    w[W_WAKE + u], w[W_HEM + u] = WAKE * sc[S_SP], T_HEM * .2 * (.06 + .5 * sc[S_SP])       # (written after the loops below, numba 0.68 leaves this line out)
    x, away = np.array([(c[k] + st.org[k, l]) * size for k in range(3)]), np.zeros(3)
    for i in range(others.shape[0]):                              # the water between two bells holds them apart
        if i == me:
            continue
        g0, g1, g2 = x[0] - others[i, 0], x[1] - others[i, 1], x[2] - others[i, 2]
        far, lim = math.sqrt(g0 * g0 + g1 * g1 + g2 * g2) + 1e-6, .95 * (size + others[i, 3])
        if far < lim:
            q = 1 - far / lim
            g = (APART * q + PRESSED * q * q) / far / size
            away[0] += g * g0
            away[1] += g * g1
            away[2] += g * g2
    for k in range(3):
        kk = U(k * LANES + l)
        w[W_VX + kk], w[W_RX + kk], w[W_0X + kk] = vb[k], wb[k], away[k]


@fast
def _felt(st, held):
    """The water every point of bell and arms feels: the tank's, what goes with the bell, and the rings."""
    X, Uw, Wt, w, R = st.X, st.U, st.Wt, st.w, st.rings
    n, tmp = 0, np.empty(3 * LANES, F)
    for l in range(LANES):
        n = max(n, int(st.sc[S_NRING, l]))
    sink = F(SINK)
    for p in range(uNF):
        i = p * V3
        bell = p < uNB
        share = (F(.35) if p % uNR >= uRR else ZERO) if bell else F(.75)
        for l in range(V3):
            tmp[l] = ZERO
        if share > ZERO:
            for k in range(n):
                _ring(R, U(k * NRG * LANES), X, i, tmp)
            if held:
                _ring(R, U(RINGS * NRG * LANES), X, i, tmp)
        near = F(-.25) if bell else -CARRY_1
        for l in range(V1):
            dx, dy, dz = X[i + l] - w[W_CX + l], X[i + V1 + l] - w[W_CY + l], X[i + V2 + l] - w[W_CZ + l]
            g = _exp(max((dx * dx + dy * dy + dz * dz) * near, F(-60)))
            Uw[i + l] = Wt[i + l] + (w[W_VX + l] + w[W_RY + l] * dz - w[W_RZ + l] * dy) * g + w[W_0X + l] + share * tmp[l]
            Uw[i + V1 + l] = Wt[i + V1 + l] + (w[W_VY + l] + w[W_RZ + l] * dx - w[W_RX + l] * dz) * g + w[W_0Y + l] + share * tmp[V1 + l]
            Uw[i + V2 + l] = Wt[i + V2 + l] - sink + (w[W_VZ + l] + w[W_RX + l] * dy - w[W_RY + l] * dx) * g + w[W_0Z + l] + share * tmp[V2 + l]


@part
def _inside(X, n, w):
    """The glass is solid, and so are the other walls: a point that meets one stops there, and the sheet lies flat against it."""
    for p in range(n):
        for l in range(V3):
            X[p * V3 + l] = min(max(X[p * V3 + l], w[W_LOX + l]), w[W_HIX + l])


@fast
def _pull(X, Le, I, J, WI, WJ, G):
    """Every link once, in its order: each pulls or pushes its two ends towards its length. Most of the time goes here."""
    for q in range(uSQ):
        i, j, e = I[q], J[q], q * V1
        gi, gj = G[q] * WI[q], G[q] * WJ[q]
        for l in range(V1):
            dx, dy, dz = X[i + l] - X[j + l], X[i + V1 + l] - X[j + V1 + l], X[i + V2 + l] - X[j + V2 + l]
            n = np.sqrt(dx * dx + dy * dy + dz * dz) + EPS9
            s = (n - Le[e + l]) / n
            a, b = s * gi, s * gj
            X[i + l] -= a * dx
            X[i + V1 + l] -= a * dy
            X[i + V2 + l] -= a * dz
            X[j + l] += b * dx
            X[j + V1 + l] += b * dy
            X[j + V2 + l] += b * dz


@fast
def _sheets(st, lk, dt):
    """Bell and arms through the parts of a step: carried by the water (hard across the sheet, easily along it), pushed, and held together."""
    X, P, V, Uw, Fo, Sg, w, act, Le = st.X, st.P, st.V, st.U, st.F, st.Sg, st.w, st.act, st.Le
    h = dt / SUBS
    for n in range(len(lk.bell)):                                 # the muscle shortens the links round the bell
        e, k, mu = lk.bell[n] * V1, lk.me[n] * V2, lk.mu[n]
        for l in range(V1):
            Le[e + l] = st.L[e + l] * (ONE - mu * act[k + l])
    an, ab, aa = F(1 - math.exp(-9 * h)), F(1 - math.exp(-1.6 * h)), F(1 - math.exp(-1.5 * SLIP * h))
    gv, hh, ih, tmp = F(1 - (1 - SMOOTH) ** (h * 240)), F(h), F(1 / h), np.empty(3 * LANES, F)
    for l in range(V3):
        w[W_PX + l] = w[W_LX + l] = ZERO
    for _ in range(SUBS):
        for p in range(uNF):
            o = p * V3
            a, b, e, f = ROUND[p, 0], ROUND[p, 1], ROUND[p, 2], ROUND[p, 3]
            at = ab if p < uNB else aa
            for l in range(V1):
                x1, y1, z1 = X[a + l] - X[b + l], X[a + V1 + l] - X[b + V1 + l], X[a + V2 + l] - X[b + V2 + l]
                x2, y2, z2 = X[e + l] - X[f + l], X[e + V1 + l] - X[f + V1 + l], X[e + V2 + l] - X[f + V2 + l]
                nx, ny, nz = y1 * z2 - z1 * y2, z1 * x2 - x1 * z2, x1 * y2 - y1 * x2
                n = ONE / (np.sqrt(nx * nx + ny * ny + nz * nz) + EPS9)
                nx, ny, nz = nx * n, ny * n, nz * n
                wx, wy, wz = Uw[o + l] - V[o + l], Uw[o + V1 + l] - V[o + V1 + l], Uw[o + V2 + l] - V[o + V2 + l]
                wn = (an - at) * (wx * nx + wy * ny + wz * nz)
                tmp[l], tmp[V1 + l], tmp[V2 + l] = at * wx + wn * nx, at * wy + wn * ny, at * wz + wn * nz
            if p < uNB:
                for l in range(V3):
                    V[o + l] += tmp[l] + Fo[o + l] * hh
                for l in range(V1):
                    x, y, z = X[o + l] - w[W_CX + l], X[o + V1 + l] - w[W_CY + l], X[o + V2 + l] - w[W_CZ + l]
                    w[W_PX + l] += tmp[l]
                    w[W_PY + l] += tmp[V1 + l]
                    w[W_PZ + l] += tmp[V2 + l]
                    w[W_LX + l] += y * tmp[V2 + l] - z * tmp[V1 + l]
                    w[W_LY + l] += z * tmp[l] - x * tmp[V2 + l]
                    w[W_LZ + l] += x * tmp[V1 + l] - y * tmp[l]
            else:
                for l in range(V3):
                    V[o + l] += tmp[l]
        for i in range(uNF * V3):
            P[i] = X[i]
            X[i] += V[i] * hh
        _pull(X, Le, lk.I, lk.J, lk.WI, lk.WJ, lk.G)
        _inside(X, uNF, w)
        for i in range(uNF * V3):
            V[i] = (X[i] - P[i]) * ih
        for p in range(uNB):                                      # the gel: a point goes a little with its neighbours
            o = p * V3
            a, b, e, f = ROUND[p, 0], ROUND[p, 1], ROUND[p, 2], ROUND[p, 3]
            for l in range(V3):
                Sg[o + l] = (V[a + l] + V[b + l] + V[e + l] + V[f + l]) * QUARTER - V[o + l]
        for i in range(uNB * V3):
            V[i] += gv * Sg[i]


@fast
def _near_origin(st):
    """Every animal's points stay near 0, where single precision is finest; `org` takes up the way it has gone. The shifts are half units: no rounding."""
    w = st.w
    for l in range(LANES):
        for k in range(3):
            c = float(w[W_CX + U(k * LANES + l)])
            if abs(c) < .75:
                continue
            d = np.rint(c * 2) / 2
            st.org[k, l] += d
            g = F(d)
            for p in range(NF):
                st.X[(p * 3 + k) * LANES + l] -= g
            for p in range(NM * NP):
                st.S[(p * 3 + k) * LANES + l] -= g
            for i in range(RINGS + 1):
                st.rings[(i * NRG + k) * LANES + l] -= g
            for i in range(RINGS):
                st.free[(i * NRG + k) * LANES + l] -= g
            w[W_CX + U(k * LANES + l)] -= g


@beside
def _step(st, lk, waves, dt, T, fr, first, others, me):
    sc, w, wv, Fo, Wt = st.sc, st.w, st.waves, st.F, st.Wt
    for l in range(LANES):
        if sc[S_T, l] >= sc[S_NEXT, l]:
            _beat(st, l, others, me[l])
        if sc[S_NEXT, l] < sc[S_T, l] - 1:
            sc[S_NEXT, l] = sc[S_T, l]
        u, size, W = U(l), sc[S_SIZE, l], st.walls[:, l]
        w[W_SIZE + u], w[W_ISIZE + u] = size, 1 / size
        for e in range(waves.shape[0]):                           # each wave of the tank's water, as this animal meets it: turns a bell radius, turns, bell radii a second
            k, turn = e * 7 * LANES + l, waves[e, 6] + waves[e, 7] * T
            for j in range(3):
                wv[k + j * LANES] = waves[e, j] * size / TAU
                turn += waves[e, j] * size * st.org[j, l]
                wv[k + (4 + j) * LANES] = waves[e, 3 + j] / size
            wv[k + 3 * LANES] = turn / TAU - math.floor(turn / TAU)
        w[W_WX + u] = st.org[0, l] * size - (W[0] + W[1]) / 2
        w[W_WY + u] = st.org[1, l] * size
        w[W_WZ + u] = st.org[2, l] * size - (W[4] + W[5]) / 2
        w[W_HX + u], w[W_HZ + u], w[W_NEAR + u], w[W_FAR + u] = (W[1] - W[0]) / 2, (W[5] - W[4]) / 2, W[2], W[3]
        for j in range(3):                                        # the walls where its points are measured
            w[W_LOX + U(j * LANES + l)], w[W_HIX + U(j * LANES + l)] = W[2 * j] / size - st.org[j, l] + SKIN, W[2 * j + 1] / size - st.org[j, l] - SKIN
    _muscle(st, dt)
    _shape(st, dt)
    held = False
    for l in range(LANES):
        _wake(st, l, dt, others, me[l])
        held = held or st.rings[(RINGS * NRG + R_G) * LANES + l] > .004
    for p in range(uNB):
        o = p * V3
        for l in range(V1):
            ride = w[W_RIDE + l]                                  # the ring held under the bell pushes it on
            Fo[o + l] += ride * w[W_AX + l]
            Fo[o + V1 + l] += ride * w[W_AY + l]
            Fo[o + V2 + l] += ride * w[W_AZ + l]
    # a third of the points look at the tank's water each step: it is slow
    tmp = np.empty(3 * LANES, F)
    for p in range(NF):
        if not first and p % 3 != fr % 3:
            continue
        i = U(p) * V3
        _water_at(st.X, i, wv, w, p >= NB, tmp)
        for l in range(V3):
            Wt[i + l] = tmp[l]
    _felt(st, held)
    _sheets(st, lk, dt)
    for l in range(LANES):                                        # what the bell took from the water, the water that goes with it has lost
        u, mw = U(l), sc[S_MW, l]
        back, turn = GEL / NB / mw, GEL / NB / (SPIN * (float(w[W_WIDE + u]) / .8) ** 5)
        for k in range(3):
            kk = U(k * LANES + l)
            w[W_VX + kk] -= w[W_PX + kk] * back
            w[W_RX + kk] -= w[W_LX + kk] * turn
    _threads(st, dt, fr, first)
    for l in range(LANES):
        sc[S_T, l] += dt
    _near_origin(st)


@beside
def _sample(X, S, w, org, size, out, middle):
    """Every point about the middle of its bell in centimetres and Unreal's axes, an animal after the other: (LANES, N, 4), the last value left at 0;
    and those middles (units)."""
    mid, cm = np.zeros(3 * LANES, F), np.empty(LANES, F)
    for p in range(uNB):
        for l in range(V3):
            mid[l] += X[p * V3 + l] * NB_1
    for l in range(LANES):
        cm[l] = size[l] * 100 * UNIT_M
        for k in range(3):
            middle[k, l] = (org[k, l] + mid[U(k * LANES + l)]) * size[l]
    for p in range(uNF):
        i = p * V3
        for l in range(V1):
            out[l, p, 0], out[l, p, 1], out[l, p, 2] = (X[i + V1 + l] - mid[V1 + l]) * cm[l], (X[i + l] - mid[l]) * cm[l], (X[i + V2 + l] - mid[V2 + l]) * cm[l]
    for s in range(uNM):
        for n in range(U1, uNP):
            i, p = (s * uNP + n) * V3, uNF + s * (uNP - U1) + n - U1
            for l in range(V1):
                out[l, p, 0], out[l, p, 1], out[l, p, 2] = (S[i + V1 + l] - mid[V1 + l]) * cm[l], (S[i + l] - mid[l]) * cm[l], (S[i + V2 + l] - mid[V2 + l]) * cm[l]


@fast
def blend(steps, at, w, lanes, rows, out):
    """The points now, of these lanes into these rows: between a block's last four steps (their places `at`, the oldest first), with their weights."""
    w0, w1, w2, w3 = F(w[0]), F(w[1]), F(w[2]), F(w[3])
    for n in range(len(lanes)):
        a, b, c, d = steps[at[0], lanes[n]].reshape(-1), steps[at[1], lanes[n]].reshape(-1), steps[at[2], lanes[n]].reshape(-1), steps[at[3], lanes[n]].reshape(-1)
        o = out[rows[n]].reshape(-1)
        for i in range(U(4 * N)):
            o[i] = w0 * a[i] + w1 * b[i] + w2 * c[i] + w3 * d[i]


@fast
def stir_specks(pos, vel, turn, live, big, lo, hi, group, centre, size, swim, rings, nr, waves, T, tick, dt):
    """The specks: carried by the tank's water, by what goes with each bell and by the rings; a sixth of them look at it anew each tick.
    centre, size, swim, rings: of the animals in the water (units). live: how much of its light each has, and whether it is going."""
    first = tick % STIR
    m = U((len(pos) - first + STIR - 1) // STIR)
    P, a, near, u = np.empty((3, m), F), np.empty((3, m), F), np.empty((4, m), F), np.empty((3, m), F)
    who = np.empty(m, np.int64)
    x, y, z, ax, ay, az, rx, ry, rz, qq, ux, uy, uz = P[0], P[1], P[2], a[0], a[1], a[2], near[0], near[1], near[2], near[3], u[0], u[1], u[2]
    for i in range(m):
        n = first + int(i) * STIR
        x[i], y[i], z[i] = pos[n, 0], pos[n, 1], pos[n, 2]
        ax[i], ay[i], az[i] = 0, 0, -.004 - .012 * big[n]
    for e in range(len(waves)):
        k0, k1, k2, turns = F(waves[e, 0] / TAU), F(waves[e, 1] / TAU), F(waves[e, 2] / TAU), F(((waves[e, 6] + waves[e, 7] * T) / TAU) % 1.0)
        rough = 1.0 if e < len(SLOW) else STILL
        v0, v1, v2 = F(waves[e, 3] * rough), F(waves[e, 4] * rough), F(waves[e, 5] * rough)
        for i in range(m):
            s = _sin1(k0 * x[i] + k1 * y[i] + k2 * z[i] + turns)
            ax[i] += v0 * s
            ay[i] += v1 * s
            az[i] += v2 * s
    for j in range(len(size)):
        s, n = F(size[j]), U0
        c0, c1, c2, one = F(centre[j, 0]), F(centre[j, 1]), F(centre[j, 2]), F(1 / size[j])
        for i in range(m):                                        # the specks within four bell radii of it, in its own measure
            dx, dy, dz = (x[i] - c0) * one, (y[i] - c1) * one, (z[i] - c2) * one
            q = dx * dx + dy * dy + dz * dz
            if q < F(16):
                who[n], rx[n], ry[n], rz[n], qq[n] = i, dx, dy, dz, q
                n += U1
        for i in range(n):
            ux[i] = uy[i] = uz[i] = ZERO
        for r in range(RINGS + 1):
            R = rings[j, r]
            if abs(R[R_G]) < .01 or RINGS > r >= nr[j]:
                continue
            o0, o1, o2, a0, a1, a2, A, G, E = F(R[0]), F(R[1]), F(R[2]), F(R[3]), F(R[4]), F(R[5]), F(R[R_R]), F(R[R_G]), F(R[R_E])
            for i in range(n):
                dx, dy, dz = rx[i] - o0, ry[i] - o1, rz[i] - o2
                h = dx * a0 + dy * a1 + dz * a2
                px, py, pz = dx - h * a0, dy - h * a1, dz - h * a2
                d = np.sqrt(px * px + py * py + pz * pz) + EPS6
                g0, g1 = _hoop(A, ZERO, E, d, h)
                g0, g1 = g0 * G / d, g1 * G
                ux[i] += g0 * px + g1 * a0
                uy[i] += g0 * py + g1 * a1
                uz[i] += g0 * pz + g1 * a2
        b0, b1, b2 = F(swim[j, 0]), F(swim[j, 1]), F(swim[j, 2])
        for i in range(n):
            g, f, k = _exp(-qq[i] * F(1 / 1.6)) * s, s * min((F(16) - qq[i]) * F(1 / 6.4), ONE), who[i]
            ax[k] += b0 * g + ux[i] * f
            ay[k] += b1 * g + uy[i] * f
            az[k] += b2 * g + uz[i] * f
    for i in range(m):
        n = first + int(i) * STIR
        for k in range(3):
            turn[n, k] = (a[k, i] - vel[n, k]) / STIR
    for n in range(len(pos)):
        k = group[n]
        for j in range(3):
            vel[n, j] += turn[n, j]
            pos[n, j] += vel[n, j] * dt
            if pos[n, j] < lo[k, j] or pos[n, j] > hi[k, j]:
                live[n, 1] = min(live[n, 1], 0.0)                 # out of the tank, or too far to be seen: its light goes
        live[n, 1] -= dt
        live[n, 0] = min(max(live[n, 0] + (dt if live[n, 1] > 0 else -dt) / 1.5, 0.0), 1.0)


@fast
def show_specks(pos, live, big, bright, glint, t, out):
    """The specks as the message wants them: centimetres, Unreal's axes, and how bright. The few big ones catch the light as they turn."""
    cm = 100 * UNIT_M
    for n in range(len(pos)):
        out[n, 0], out[n, 1], out[n, 2] = pos[n, 1] * cm, pos[n, 0] * cm, pos[n, 2] * cm
        e, s = live[n, 0], .5 + .5 * _sin1(F((t * glint[n, 0] + glint[n, 1]) / TAU % 1.0))
        out[n, 3] = 100 * bright[n] * (1 - big[n] * (.6 - .6 * (s * s * s) ** 2)) * e * e * (3 - 2 * e)


class Block:
    """LANES animals that are worked out together. `who`: their numbers, from which all that is their own follows."""

    def __init__(self, who, sizes=None, power=None, rest=None, dt: float = 1 / HZ, order=ORDER):
        z = lambda *n: np.zeros(int(np.prod(n)) * LANES, F)       # noqa: E731
        self.dt, self.steps, self.links = float(dt), 0, _links(order, dt / SUBS)
        self.st = st = St(sc=np.zeros((NSC, LANES)), w=z(77), rng=np.zeros(LANES, np.int64), X=z(NF, 3), P=z(NF, 3), V=z(NF, 3), U=z(NF, 3), Wt=z(NF, 3), F=z(NB, 3), Sg=z(NB, 3),
                          L=z(NQ), Le=z(NQ), act=z(NB, 2), mus=z(NM, 4), aim=np.zeros((3, LANES)), rv=np.zeros((3, LANES)), org=np.zeros((3, LANES)), rings=z(RINGS + 1, NRG),
                          S=z(NM, NP, 3), thL=z(NM), B=z(NR), free=z(RINGS, NRG), fed=np.zeros((LANES, 6), F), Rk=z(NR, 4), C=z(NM, NP, 3), Cp=z(NM, NP, 3),
                          waves=z(len(WAVES), 7), walls=np.tile(np.array([[-1e4], [1e4]] * 3), (1, LANES)))
        for l, i in enumerate(who):
            R = Rng(int(i) * 7919 + 13)
            X, L, _ = grow(R)
            up = np.array([R.n(), R.n() - .3, R.n() + .1])        # it begins heading anywhere
            b = np.array([R.n(), R.n(), R.n()])
            up /= np.linalg.norm(up)
            a = np.cross(up, b)
            a /= np.linalg.norm(a)
            X = X @ np.stack([a, np.cross(up, a), up])
            st.X.reshape(NF, 3, LANES)[:, :, l] = X - X[:NB].mean(0)
            st.L.reshape(NQ, LANES)[:, l] = L[order]
            size = R.u(.62, .98) if sizes is None else float(sizes[l])
            sc, t = st.sc[:, l], R.u(0, 50)
            sc[S_SIZE], sc[S_TEMPO], sc[S_T], sc[S_W1], sc[S_LASTC] = size, (.62 + .5 * size / .8) * R.u(.9, 1.15), t, .86, .12
            sc[S_NEXT], sc[S_LAST], sc[S_FUEL], sc[S_RUN], sc[S_FIT] = t + R.u(.5, 4), t, R.u(.2, 1), R.u() < .5, R.u(.8, 1.25)
            sc[S_OUP] = sc[S_ODN] = 1
            sc[S_POWER], sc[S_REST] = 1.0 if power is None else power[l], 1.0 if rest is None else rest[l]
            st.w.reshape(-1, LANES)[int(W_AX) // LANES:int(W_AX) // LANES + 3, l] = st.aim[:, l] = up
            r = Rng(77 + int(math.floor(sc[S_TEMPO] * 1e5)))
            st.thL.reshape(NM, LANES)[:, l] = [T_LEN * (1 + .15 * math.sin(s * TAU / NM * 2 + 1) + .10 * r.n()) for s in range(NM)]
            st.rng[l] = R.a[0]
        st.Le[:] = st.L
        for r in (st.rings.reshape(-1, NRG, LANES), st.free.reshape(-1, NRG, LANES)):
            r[:, R_R], r[:, R_E] = .5, .2
        st.rings.reshape(-1, NRG, LANES)[RINGS, R_E] = .25
        nobody = np.zeros((0, 4))
        for l in range(LANES):
            _beat(st, l, nobody, -1)

    walls = property(lambda s: s.st.walls)                        # (6, LANES): low and high x, y, z of each one's tank, units
    size = property(lambda s: s.st.sc[S_SIZE])
    open = property(lambda s: s.st.sc[S_OPEN])                    # the mean radius of the opening, in bell radii
    beats = property(lambda s: s.st.sc[S_BEATS])
    axis = property(lambda s: s._rows(W_AX))                      # crown-ward
    centre = property(lambda s: s._rows(W_CX))                    # its middle and its rings, bell radii from `org`
    swim = property(lambda s: s._rows(W_VX))                      # how fast the water goes that goes with it: its own swimming, bell radii a second
    rings = property(lambda s: s.st.rings.reshape(RINGS + 1, NRG, LANES))

    def _rows(self, at):
        k = int(at) // LANES
        return self.st.w.reshape(-1, LANES)[k:k + 3]

    def middles(self) -> np.ndarray:
        """(LANES, 3), units: where each one's middle is."""
        return ((self._rows(W_CX) + self.st.org) * self.size).T

    def put(self, lane: int, at) -> None:
        """One animal somewhere else at once, as it is: only for one that nobody sees."""
        self.st.org[:, lane] = np.asarray(at, float) / self.size[lane] - self._rows(W_CX)[:, lane]

    def step(self, T: float, others: np.ndarray, me: np.ndarray) -> None:
        """T: the water's time. others: (n, 4), places (units) and sizes of all the animals in the water; me: (LANES,), each lane's row there, or -1."""
        self.steps += 1
        _step(self.st, self.links, WAVES, self.dt, float(T), self.steps, self.steps == 1, others, me)

    def sample(self, out: np.ndarray, middle: np.ndarray) -> None:
        """out: (LANES, N, 4), centimetres; middle: (3, LANES), units."""
        _sample(self.st.X, self.st.S, self.st.w, self.st.org, self.size, out, middle)
