"""The deep sea's anglerfish for the running world: the motion stage's fish (aquarium/tools/deep_sea_motion.py: `Angler`, `Reflex`, `Habits`, judged beside
the two MBARI films; aquarium/handover/wip/deep-sea/motion.md), every sum of it, as compiled loops, at any size.

A dark ball that hardly moves, pushed slowly along by a limp rear that never stops beating. PER pieces on aquarium/service/world/swim.py, rewritten
each step from the shape the fish makes. Nothing here sets where it is or how fast it goes: `_think` chooses an effort, a turn and a tilt, `_act`
turns those into what the tail and the two side fins do, `_shape` moves them on, and swim.py says what comes of it.

New beside the motion stage's fish:
- **The film's outline and a rear that snakes** (the keeper, 24 Dec): half the animal is taper, and the wave takes all of it.
- **It keeps its depth by its scull.** It is lighter than the water (`lift_n`) and hangs head down, so its scull presses it down and its lift
  carries it up: it feels itself rise or sink and sculls harder or easier (`depth_gain`). The motion stage's sank 5 cm/s whenever it sculled.
- **A jaw** (`GAPE`): it hangs open and moves a little with its slow breath, yawns now and then, and snaps at what comes near its lips.
- Any size: lengths, areas, masses and beats follow from the fish's own scale.
"""
from __future__ import annotations

import math
from typing import NamedTuple

import numpy as np

from aquarium.service.world import solids as SO
from aquarium.service.world import swim as W

fast = SO.fast_for(__file__, "solids.py", "swim.py")
part = SO.part

# ------------------------------------------------------------------------------------------------------------------ the body, as the motion stage has it
# Metres, for a fish of scale 1 (FULL long, tail fan and all). Body axes: x right, y up, z toward the tail; the origin is where its lift acts.
# The outline is the black seadevil's of the film (the shapes stage's table, wip/deep-sea/shapes.md): a head that is all mouth and tapers into a long tail.
FULL = .60
Z_AT = np.array([-.18, -.14, -.10, -.06, -.02, .02, .06, .10, .15, .20, .235, .262])
TOP = np.array([.040, .080, .092, .098, .102, .104, .101, .088, .064, .045, .036, .031])
BOT = np.array([.080, .104, .112, .114, .113, .111, .106, .093, .067, .045, .036, .031])
HALF = np.array([.050, .082, .096, .100, .097, .086, .069, .050, .031, .017, .0105, .0045])
STA = np.array([-.155, -.105, -.05, .005, .06, .115, .165, .215])
NS = len(STA)
# The wave: it starts just behind the side fins' arms (the skull is bone), is strong at once and grows on to the fan's soft tips. All of one lies along the
# rear: the film's S. aquarium/tools/deep_sea_motion.py draws with these same numbers.
BEND0, ZJ, TIP, WAVE = .02, .24, .42, .36
QUICKLY, REACH_ROOT, REACH_TIP, LATE = .10, .62, 1.35, 1.6
AXIAL, ROUND, CROSS, FORM, PLATE, EDGE, THICK = .40, .50, 1.0, .95, 1.2, .20, .004          # FORM: a gaping scoop, pushed mouth first
TAIL_L, TAIL_H = .175, (.050, .105)
DORSAL_Z, DORSAL_LONG, DORSAL_AREA = .139, .092, (.0030, .0085)          # the back fan: its middle, its rays, its area closed and open
ANAL_Z, ANAL_LONG, ANAL_AREA = .185, .062, (.0010, .0028)
PECT_AT = np.array([.074, -.020, .052])
PECT_OUT = np.array([.80, .10, .60]) / math.sqrt(.80 ** 2 + .10 ** 2 + .60 ** 2)
PECT_L, PECT_AREA = .128, (.0020, .0060)
ROD_AT, ROD_L, ROD_REST = np.array([0, .093, -.046]), .165, math.radians(-66)
SNOUT = -.18
I_TAIL, I_DORSAL, I_ANAL, I_PECT, I_ROD, PER = NS, NS + 2, NS + 3, NS + 4, NS + 6, NS + 7
BALL = .13                                      # the ball of its body, for what another feels of it
WASH = 9.0


def prof(a, z):
    return np.interp(z, Z_AT, a)


_smooth = lambda x: np.clip(x, 0, 1) ** 2 * (3 - 2 * np.clip(x, 0, 1))      # noqa: E731
NG = 40
GRID = np.linspace(BEND0, TIP, NG)
RISE_ = _smooth((GRID - BEND0) / QUICKLY) * (REACH_ROOT + (REACH_TIP - REACH_ROOT) * (GRID - BEND0) / (TIP - BEND0))
CURVE_ = _smooth((GRID - BEND0) / (ZJ - BEND0))
MID = (prof(TOP, STA) - prof(BOT, STA)) / 2
D_TOP, A_BOT = float(prof(TOP, DORSAL_Z)), float(prof(BOT, ANAL_Z))

# ------------------------------------------------------------------------------------------------------------------ what each fish is doing: one line a fish
(EFFORT, CURVE, OWN, FANW, PF, PU, DIP, Q, AMP, BIAS, HZ, FAN, PRATE, PQ, PAMP, PLANE, PHI, PSI, OPEN, ROD, WASHED, GAPE,
 TURN, GO, BACK, TILT, YAWING, WAY, RISE, PITCH, NOD, UP, FID, ITCH, ITCH2,
 TURN_LEFT, GO_LEFT, HANG_LEFT, E0, HOME, FLICK_LEFT, FLICK_FOR, YAWN_LEFT, GULP_LEFT, GULP_WAIT, BREATH, SCALE, QUICK, LIFT, LUNGED, NCOL) = np.cumsum(
    [0, 1, 1, 1, 3, 2, 2, 1, 1, 1, 1, 1, 3, 2, 2, 2, 2, 2, 2, 2, 1, 3, 1,
     1, 1, 1, 1, 1, 1, 1, 1, 1, 3, 4, 4, 4,
     1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1]).tolist()      # FANW, FAN: tail, back, belly; the side fins' pairs: left, right; FID..: left forward, left up, right forward, right up

LAZY, SINK = math.radians(7.0), .004
_CFG = ("turn_every_s", "turn_deg_s", "turn_for_s", "effort", "rest_effort", "scull_for_s", "rest_for_s", "tilt_every_s", "tilt_deg", "depth_every_s", "depth", "depth_slack_m", "depth_in_s",
        "depth_gain", "flick_every_s", "flick_for_s", "fan_every_s", "yawn_every_s", "yawn_s", "breath_s", "gulp_m", "gulp_again_s", "berth_m", "wall_m")
_WIDE = {"turn_deg_s", "turn_for_s", "effort", "scull_for_s", "rest_for_s", "tilt_deg", "depth", "flick_for_s"}
Cfg = NamedTuple("Cfg", [(k, np.ndarray if k in _WIDE else float) for k in _CFG])


def cfg(d: dict) -> Cfg:
    return Cfg(*(np.array(d[k], float) if k in _WIDE else float(d[k]) for k in _CFG))


# ------------------------------------------------------------------------------------------------------------------ compiled

@part
def _clip(v, lo, hi):
    return lo if v < lo else hi if v > hi else v


@part
def _sm(x):
    x = _clip(x, 0.0, 1.0)
    return x * x * (3 - 2 * x)


@part
def _toward(v, want, most):
    return v + _clip(want - v, -most, most)


@part
def _line(amp, bias, q, beta, cx, cz):
    """The rear's middle line now (motion.line): a wave that starts at the ball and runs out to the fan's tips, on a curve that steers."""
    step = GRID[1] - GRID[0]
    ps = pc = 0.0
    cx[0], cz[0] = 0.0, BEND0
    for i in range(NG):
        b = amp * RISE_[i] * math.sin(2 * math.pi * (q - (GRID[i] - BEND0) / WAVE)) + bias * CURVE_[i]
        s, c = math.sin(b), math.cos(b)
        beta[i] = b
        if i:
            cx[i] = cx[i - 1] + (s + ps) / 2 * step
            cz[i] = cz[i - 1] + (c + pc) / 2 * step
        ps, pc = s, c


@part
def _bent(x, y, z, beta, cx, cz):
    """A body point with the rear on that line: where it is, and the line's angle there."""
    if z <= BEND0:
        return x, y, z, 0.0
    zc = min(z, TIP)
    f = (zc - BEND0) / (GRID[1] - GRID[0])
    i = min(int(f), NG - 2)
    f -= i
    b = beta[i] * (1 - f) + beta[i + 1] * f
    mx, mz = cx[i] * (1 - f) + cx[i + 1] * f, cz[i] * (1 - f) + cz[i + 1] * f
    s, c, past = math.sin(b), math.cos(b), z - zc
    return mx + x * c + past * s, y, mz - x * s + past * c, b


@part
def _put(r, t, n, b, e, k, at):
    """A piece on the line. at: what `_bent` gave: its place and the line's angle there."""
    x, y, z, a = at
    r[e, 0], r[e, 1], r[e, 2] = x * k, y * k, z * k
    s, c = math.sin(a), math.cos(a)
    t[e, 0], t[e, 1], t[e, 2] = s, 0.0, c
    n[e, 0], n[e, 1], n[e, 2] = c, 0.0, -s
    b[e, 0], b[e, 1], b[e, 2] = 0.0, 1.0, 0.0


@part
def _plate(e, k, area, height, long, edge, lift, mu, mn, kn, kt, ln, qn):
    rho, k2 = W.RHO, k * k
    mu[e] = rho * THICK * area * k2 * k
    mn[e] = rho * math.pi / 4 * height * height * long * .6 * k2 * k
    kn[e] = .5 * rho * PLATE * area * k2
    kt[e] = .5 * rho * .02 * 2 * area * k2
    ln[e] = .5 * rho * lift * area * k2
    qn[e] = edge * rho * math.pi / 4 * height * height * k2


@fast
def _shape(dt, N, start, beat, swing, limp, r, t, n, b, mu, mn, kn, kt, ln, sn, qn):
    """Move the fins on and rewrite the pieces (motion.Angler.shape). limp: what a stiff tail fan's push across itself, and its trailing edge's pull, are left
    with in rays that fold through every beat."""
    beta, cx, cz = np.empty(NG), np.empty(NG), np.empty(NG)
    e0, f1, f2, d, ev, w, g = np.empty(3), np.empty(3), np.empty(3), np.empty(3), np.empty(3), np.empty(3), np.empty(3)
    for f in range(N.shape[0]):
        S = N[f]
        k, q = S[SCALE], S[QUICK]
        # the tail
        on = .50 + .50 * _sm(S[EFFORT] / .25)
        S[AMP] = _toward(S[AMP], on * (swing[0] + swing[1] * S[EFFORT]), .30 * dt)
        S[HZ] += (S[OWN] * q * (beat[0] + beat[1] * S[EFFORT]) - S[HZ]) * min(dt / 1.5, 1.0)
        S[Q] = (S[Q] + S[HZ] * dt) % 1.0
        S[BIAS] = _toward(S[BIAS], S[CURVE], .25 * dt)
        for j in range(3):
            S[FAN + j] = _toward(S[FAN + j], S[FANW + j], dt / 1.2)
        # the rod
        S[ROD] = .95 * math.sin(math.pi * S[DIP]) ** 2
        base = start + f * PER
        _line(S[AMP], S[BIAS], S[Q], beta, cx, cz)
        for j in range(NS):
            _put(r, t, n, b, base + j, k, _bent(0.0, MID[j], STA[j], beta, cx, cz))
        for j in range(2):
            _put(r, t, n, b, base + I_TAIL + j, k, _bent(0.0, 0.0, ZJ + (.30 + .50 * j) * TAIL_L, beta, cx, cz))
        for j in range(2):                                                    # the back and the belly fan: their middles come after their roots
            o = S[FAN + 1 + j]
            off = (DORSAL_LONG if j == 0 else ANAL_LONG) * (.18 + .30 * o)
            y = D_TOP + off if j == 0 else -(A_BOT + off)
            _line(S[AMP], S[BIAS], S[Q] - LATE * off, beta, cx, cz)
            _put(r, t, n, b, base + I_DORSAL + j, k, _bent(0.0, y, (DORSAL_Z if j == 0 else ANAL_Z) + .03, beta, cx, cz))
            lo, hi = DORSAL_AREA if j == 0 else ANAL_AREA
            area = lo + o * (hi - lo)
            _plate(base + I_DORSAL + j, k, area, area / .08, .08, 0.0, 1.6, mu, mn, kn, kt, ln, qn)
        h = TAIL_H[0] + S[FAN] * (TAIL_H[1] - TAIL_H[0])
        _plate(base + I_TAIL, k, .5 * TAIL_L * h * .8, h * .8, .5 * TAIL_L, 0.0, 0.0, mu, mn, kn, kt, ln, qn)
        _plate(base + I_TAIL + 1, k, .5 * TAIL_L * h * 1.2, h * 1.2, .5 * TAIL_L, EDGE * limp[1], 0.0, mu, mn, kn, kt, ln, qn)
        kn[base + I_TAIL] *= limp[0]
        kn[base + I_TAIL + 1] *= limp[0]
        sn[base + I_TAIL + 1] = W.RHO * math.pi / 4 * (h * 1.2 * k) ** 2 * limp[1]
        # the side fins: they row in the plane the push is wanted in, and flutter when none is
        for s in range(2):
            fwd, up = S[PF + s], S[PU + s]
            amp = .16 + min(math.sqrt(fwd * fwd + up * up), 1.0) * .50
            S[PAMP + s] = _toward(S[PAMP + s], amp, 1.2 * dt)
            turn = (math.atan2(up, fwd) - S[PLANE + s] + math.pi) % (2 * math.pi) - math.pi
            S[PLANE + s] += _clip(turn, -3.0 * dt, 3.0 * dt)
            S[PQ + s] = (S[PQ + s] + S[OWN] * q * (.40 + .45 * S[PAMP + s]) * dt) % 1.0
            p = S[PQ + s]
            x = -math.cos(math.pi * p / .45) if p < .45 else math.cos(math.pi * (p - .45) / .55)
            S[PRATE + s] = (S[PAMP + s] * x - S[PHI + s]) / dt if dt > 0 else 0.0
            S[PHI + s] = S[PAMP + s] * x
            feather = _sm((p - .45 + .08) / .16) * (1 - _sm((p - .84) / .16))
            work = _sm((S[PAMP + s] - .17) / .12)
            S[PSI + s] = math.radians(42) * feather * work
            if dt > 0:
                S[OPEN + s] = _toward(S[OPEN + s], (1 - .8 * feather) * work + .45 * (1 - work), dt / .12)
            sign = -1.0 if s == 0 else 1.0
            e0[0], e0[1], e0[2] = PECT_OUT[0] * sign, PECT_OUT[1], PECT_OUT[2]
            f1[0], f1[1], f1[2] = -e0[2] * e0[0], -e0[2] * e0[1], 1 - e0[2] * e0[2]
            m = math.sqrt(f1[0] ** 2 + f1[1] ** 2 + f1[2] ** 2)
            f1 /= m
            f2[0], f2[1], f2[2] = e0[1] * f1[2] - e0[2] * f1[1], e0[2] * f1[0] - e0[0] * f1[2], e0[0] * f1[1] - e0[1] * f1[0]
            if f2[1] > 0:
                f2 *= -1.0
            cp, sp = math.cos(S[PLANE + s]), math.sin(S[PLANE + s])
            c, si = math.cos(S[PHI + s]), math.sin(S[PHI + s])
            for i in range(3):
                d[i] = cp * f1[i] + sp * f2[i]
                ev[i] = c * e0[i] + si * d[i]
                w[i] = -si * e0[i] + c * d[i]
            g[0], g[1], g[2] = ev[1] * w[2] - ev[2] * w[1], ev[2] * w[0] - ev[0] * w[2], ev[0] * w[1] - ev[1] * w[0]
            c, si = math.cos(S[PSI + s]), math.sin(S[PSI + s])
            e = base + I_PECT + s
            for i in range(3):
                b[e, i], n[e, i], t[e, i] = ev[i], c * w[i] + si * g[i], -si * w[i] + c * g[i]
                r[e, i] = (PECT_AT[i] * (sign if i == 0 else 1.0) + ev[i] * .55 * PECT_L) * k
            area = PECT_AREA[0] + S[OPEN + s] * (PECT_AREA[1] - PECT_AREA[0])
            _plate(e, k, area, area / PECT_L, PECT_L, 0.0, 1.2, mu, mn, kn, kt, ln, qn)
        th = ROD_REST + S[ROD]
        ry, rz = math.cos(th), -math.sin(th)
        e = base + I_ROD
        r[e, 0], r[e, 1], r[e, 2] = 0.0, (ROD_AT[1] + .5 * ROD_L * ry) * k, (ROD_AT[2] + .5 * ROD_L * rz) * k
        t[e, 0], t[e, 1], t[e, 2] = 0.0, ry, rz
        n[e, 0], n[e, 1], n[e, 2] = 1.0, 0.0, 0.0
        b[e, 0], b[e, 1], b[e, 2] = 0.0, rz, -ry


@fast
def _think(dt, t, N, X, R, C, U, near, way, prey, zfar, sea_face, news):
    """The urges, each with its own clock (motion.Habits), and what they react to. U (n, 24): this step's random numbers, 0..1. near, way: metres of
    clear water between its body and the nearest solid thing or other angler, and the way from it. prey: places of what it could snap at."""
    for f in range(N.shape[0]):
        S, u = N[f], U[f]
        nx, ny, nz = -R[f, 0, 2], -R[f, 1, 2], -R[f, 2, 2]
        flat = math.sqrt(nx * nx + nz * nz)
        fx, fz = nx / max(flat, 1e-6), nz / max(flat, 1e-6)
        # turn, now and then; from beyond the lamps' reach rather back toward it
        S[TURN_LEFT] -= dt
        if S[TURN_LEFT] <= 0:
            S[TURN] = 0.0
        far = X[f, 2] < zfar
        if S[TURN_LEFT] <= -1.0 and (u[0] < dt / C.turn_every_s or (far and fz < .3 and u[0] < dt / 2.0)):
            side = 1.0 if u[1] < .5 else -1.0
            if far:
                side = 1.0 if fx < 0 else -1.0                                # clockwise seen from above is a turn to the right: toward the glass by the shorter way
            S[TURN] = side * math.radians(C.turn_deg_s[0] + u[2] * (C.turn_deg_s[1] - C.turn_deg_s[0]))
            S[TURN_LEFT] = C.turn_for_s[0] + u[3] * (C.turn_for_s[1] - C.turn_for_s[0])
        # scull on, or rest
        S[GO_LEFT] -= dt
        S[HANG_LEFT] -= dt
        if S[GO_LEFT] <= 0 and S[HANG_LEFT] <= 0:
            S[HANG_LEFT] = C.rest_for_s[0] + u[4] * (C.rest_for_s[1] - C.rest_for_s[0])
            S[GO_LEFT] = S[HANG_LEFT] + C.scull_for_s[0] + u[5] * (C.scull_for_s[1] - C.scull_for_s[0])
            S[E0] = C.effort[0] + u[6] * (C.effort[1] - C.effort[0])
            news[0] += 1
        S[GO] = C.rest_effort if S[HANG_LEFT] > 0 else S[E0]                # it never stops: at rest a slower, smaller wave, and it rises a little
        # its depth: it takes to another now and then; far above it, it does not rest
        if u[7] < dt / C.depth_every_s:
            S[HOME] = C.depth[0] + u[8] * (C.depth[1] - C.depth[0])
        if X[f, 1] - S[HOME] > C.depth_slack_m and S[HANG_LEFT] > 0:
            S[HANG_LEFT] = 0.0
        # its tilt
        if u[9] < dt / C.tilt_every_s:
            S[TILT] = math.radians(C.tilt_deg[0] + u[10] * (C.tilt_deg[1] - C.tilt_deg[0]))
        # a solid thing or another of its kind close by: it swings its snout away and sculls off
        lie = math.sqrt(way[f, 0] ** 2 + way[f, 2] ** 2)
        if near[f] < C.berth_m and lie > .3:
            wx, wz = way[f, 0] / lie, way[f, 2] / lie
            clear = fx * wx + fz * wz
            if clear < .6:
                S[TURN] = (-1.0 if fz * wx - fx * wz >= 0 else 1.0) * math.radians(12)
                S[TURN_LEFT] = max(S[TURN_LEFT], .5)
            S[GO] = max(S[GO], .6) if clear > .2 else .35
        # the glass close ahead: it eases, backs with its side fins and turns away the way it is already turning
        ahead = 1e9
        if nz > .05:
            ahead = (sea_face - (X[f, 2] + nz * .18 * S[SCALE])) / nz
        S[BACK] = 0.0
        if ahead < C.wall_m:
            S[GO] = min(S[GO], .35)
            S[BACK] = .7
            if abs(S[TURN]) < 1e-4:
                S[TURN] = (1.0 if S[YAWING] >= 0 else -1.0) * math.radians(14)
            S[TURN_LEFT] = max(S[TURN_LEFT], .5)
        # the lure
        if S[FLICK_LEFT] <= 0 and u[11] < dt / C.flick_every_s:
            S[FLICK_FOR] = C.flick_for_s[0] + u[12] * (C.flick_for_s[1] - C.flick_for_s[0])
            S[FLICK_LEFT] = S[FLICK_FOR]
            news[1] += 1
        elif S[FLICK_LEFT] > 0:
            S[FLICK_LEFT] = max(S[FLICK_LEFT] - dt, 0.0)
        S[DIP] = 1 - S[FLICK_LEFT] / S[FLICK_FOR] if S[FLICK_LEFT] > 0 else 0.0
        # the fans
        for j in range(3):
            if u[13 + j] < dt / C.fan_every_s:
                S[FANW + j] = .25 + .75 * u[16 + j]
        # the jaw: it breathes, yawns, and snaps at what comes near its lips
        S[YAWN_LEFT] -= dt
        S[GULP_LEFT] -= dt
        S[GULP_WAIT] -= dt
        if S[YAWN_LEFT] <= 0 and u[19] < dt / C.yawn_every_s:
            S[YAWN_LEFT] = C.yawn_s
            news[2] += 1
        S[LUNGED] = -1.0
        if S[GULP_WAIT] <= 0:
            lx, ly, lz = X[f, 0] + nx * .2 * S[SCALE], X[f, 1] + ny * .2 * S[SCALE], X[f, 2] + nz * .2 * S[SCALE]
            for j in range(prey.shape[0]):
                if (prey[j, 0] - lx) ** 2 + (prey[j, 1] - ly) ** 2 + (prey[j, 2] - lz) ** 2 < C.gulp_m ** 2:
                    S[GULP_LEFT], S[GULP_WAIT], S[LUNGED] = .45, C.gulp_again_s, j
                    news[3] += 1
                    break
        S[BREATH] = (S[BREATH] + dt / (C.breath_s * S[OWN])) % 1.0
        want = .66 + .10 * math.sin(2 * math.pi * S[BREATH])                   # both films' fish hang with the mouth open
        rate = .5
        if S[YAWN_LEFT] > 0:                                                   # half shut, then as wide as it goes
            want = .66 - .34 * math.sin(2 * math.pi * (1 - S[YAWN_LEFT] / C.yawn_s))
            rate = 1.5
        if S[GULP_LEFT] > 0:
            want, rate = (1.0, 14.0) if S[GULP_LEFT] > .28 else (0.0, 12.0)
        S[GAPE] = _toward(S[GAPE], want, rate * dt)


@fast
def _act(dt, N, X, R, xi, flow, Z, C):
    """What it feels, and what its fins do to get what it wants (motion.Reflex.sense and .act). Z (n, 4): this step's noise."""
    k, late = min(dt / .4, 1.0), min(dt / 1.5, 1.0)
    for f in range(N.shape[0]):
        S = N[f]
        vx, vy, vz = xi[f, 0] - flow[f, 0], xi[f, 1] - flow[f, 1], xi[f, 2] - flow[f, 2]
        ox = R[f, 0, 0] * xi[f, 3] + R[f, 1, 0] * xi[f, 4] + R[f, 2, 0] * xi[f, 5]
        oy = R[f, 0, 1] * xi[f, 3] + R[f, 1, 1] * xi[f, 4] + R[f, 2, 1] * xi[f, 5]
        oz = R[f, 0, 2] * xi[f, 3] + R[f, 1, 2] * xi[f, 4] + R[f, 2, 2] * xi[f, 5]
        ux, uy, uz = R[f, 1, 0], R[f, 1, 1], R[f, 1, 2]
        S[UP], S[UP + 1], S[UP + 2] = ux, uy, uz
        S[PITCH] = math.asin(_clip(-uz, -1.0, 1.0))
        S[NOD] += (ox - S[NOD]) * k
        S[YAWING] += (-(ox * ux + oy * uy + oz * uz) - S[YAWING]) * late
        S[WAY] += (-(vx * R[f, 0, 2] + vy * R[f, 1, 2] + vz * R[f, 2, 2]) - S[WAY]) * k
        S[RISE] += (vy - S[RISE]) * k
        want = S[TURN] - S[YAWING]
        if abs(S[TURN]) < 1e-4:
            want = math.copysign(max(abs(want) - LAZY, 0.0), want)
        by_tail, by_fins = want * uy, want * uz
        # its depth, by its scull: head down, the harder it sculls the less it rises
        go = S[GO]
        if S[HANG_LEFT] <= 0:
            wanted = _clip((S[HOME] - X[f, 1]) / C.depth_in_s, -.02, .02)
            go = _clip(go + C.depth_gain * (S[RISE] - wanted) * max(-math.sin(S[PITCH]), 0.0), .16, 1.0)
        S[EFFORT] = _toward(S[EFFORT], go, .35 * dt)
        S[CURVE] = _clip(3.0 * by_tail, -.55, .55) * (.25 + .75 * S[EFFORT])
        for j in range(4):
            S[ITCH + j] += -S[ITCH + j] * dt / 2.5 + Z[f, j] * .13 * math.sqrt(dt / 2.5 * 2)
            S[ITCH2 + j] += (S[ITCH + j] - S[ITCH2 + j]) * min(dt / .45, 1.0)
            S[FID + j] += (S[ITCH2 + j] - S[FID + j]) * min(dt / .45, 1.0)
        nod = _clip(-1.6 * (S[TILT] - S[PITCH]) + 5.0 * S[NOD], -.7, .7)
        # its back: how far it has rolled about its own length, as an angle, which counts as much as it is not head down (head down, a roll about its length
        # is a turn about the vertical, the side fins' to make). Past a quarter turn the righting comes first, as in any fish: the side fins stop rowing
        # the turn and push it back over as hard as they can (run 5: rowing a turn, it rolled belly up 3 to 5 % of the time, the rod hanging under it)
        under = _clip((abs(math.atan2(ux, uy)) - 1.0) / .6, 0.0, 1.0) * _clip(math.hypot(ux, uy) / .5, 0.0, 1.0)
        level = _clip(1.5 * ux, -.6, .6) * (1.0 - under) + 1.2 * _clip(ux / .15, -1.0, 1.0) * under
        for s in range(2):
            sign = 1.0 if s == 0 else -1.0
            S[PF + s] = -S[BACK] + sign * _clip(2.0 * by_tail, -.5, .5) + S[FID + 2 * s]
            S[PU + s] = sign * (_clip(9.0 * by_fins, -1.2, 1.2) * (1.0 - under) + level) + nod + S[FID + 2 * s + 1]


@fast
def _forces(N, start, owner0, R, r, mass, trim, push):
    """Its weight does not sit where its lift does: a couple, as forces on the pieces that sum to nothing; and its lift is swim.py's `sink`."""
    J, rho = np.empty((3, 3)), np.empty((PER, 3))
    tau = np.empty(3)
    for f in range(N.shape[0]):
        o, k = owner0 + f, N[f, SCALE]
        w = mass[f] * W.G
        ax = (R[o, 0, 0] * trim[0] + R[o, 0, 1] * trim[1] + R[o, 0, 2] * trim[2]) * k
        az = (R[o, 2, 0] * trim[0] + R[o, 2, 1] * trim[1] + R[o, 2, 2] * trim[2]) * k
        tau[0], tau[1], tau[2] = az * w, 0.0, -ax * w                          # (R trim) x (0, -w, 0)
        m = np.zeros(3)
        for e in range(PER):
            for i in range(3):
                rho[e, i] = R[o, i, 0] * r[start + f * PER + e, 0] + R[o, i, 1] * r[start + f * PER + e, 1] + R[o, i, 2] * r[start + f * PER + e, 2]
                m[i] += rho[e, i] / PER
        J[:] = 0.0
        for e in range(PER):
            for i in range(3):
                rho[e, i] -= m[i]
            q = rho[e, 0] ** 2 + rho[e, 1] ** 2 + rho[e, 2] ** 2
            for i in range(3):
                J[i, i] += q
                for j in range(3):
                    J[i, j] -= rho[e, i] * rho[e, j]
        a = np.linalg.solve(J, tau)
        for e in range(PER):
            p = start + f * PER + e
            push[p, 0] += a[1] * rho[e, 2] - a[2] * rho[e, 1]
            push[p, 1] += a[2] * rho[e, 0] - a[0] * rho[e, 2]
            push[p, 2] += a[0] * rho[e, 1] - a[1] * rho[e, 0]


@fast
def _wash(dt, N, start, owner0, R, xi, r, n, flow):
    """The fans' soft rays lean over with the water that passes them (drawn only)."""
    for f in range(N.shape[0]):
        o = owner0 + f
        for j in range(3):
            e = start + f * PER + (I_TAIL + 1 if j == 0 else I_DORSAL + j - 1)
            arm, face = np.empty(3), np.empty(3)
            for i in range(3):
                arm[i] = R[o, i, 0] * r[e, 0] + R[o, i, 1] * r[e, 1] + R[o, i, 2] * r[e, 2]
                face[i] = R[o, i, 0] * n[e, 0] + R[o, i, 1] * n[e, 1] + R[o, i, 2] * n[e, 2]
            v = ((xi[o, 0] + xi[o, 4] * arm[2] - xi[o, 5] * arm[1] - flow[e, 0]) * face[0] + (xi[o, 1] + xi[o, 5] * arm[0] - xi[o, 3] * arm[2] - flow[e, 1]) * face[1]
                 + (xi[o, 2] + xi[o, 3] * arm[1] - xi[o, 4] * arm[0] - flow[e, 2]) * face[2])
            N[f, WASHED + j] += (_clip(-WASH * v, -.7, .7) - N[f, WASHED + j]) * min(dt / .6, 1.0)


@fast
def _feel(X, scale, start, room, S, near, way):
    """Metres of clear water between each fish's ball and the nearest solid thing, moving ones and others of its kind too, and the way out from it."""
    for f in range(X.shape[0]):
        g, nx, ny, nz, kind, _i = SO.nearest_of(X[f, 0], X[f, 1], X[f, 2], room, S, 1)
        near[f], way[f, 0], way[f, 1], way[f, 2] = g - .8 * BALL * scale[f], nx, ny, nz
        for o in range(X.shape[0]):
            if o == f:
                continue
            dx, dy, dz = X[f, 0] - X[o, 0], X[f, 1] - X[o, 1], X[f, 2] - X[o, 2]
            d = max(math.sqrt(dx * dx + dy * dy + dz * dz), 1e-6)
            g = d - BALL * (scale[f] + scale[o])
            if g < near[f]:
                near[f], way[f, 0], way[f, 1], way[f, 2] = g, dx / d, dy / d, dz / d


# ------------------------------------------------------------------------------------------------------------------ the fish of a world

class Anglers:
    """`n` anglerfish: pieces `start` on and bodies `first` on of a world's Pieces and Swim. `N`: what each is doing, a line a fish (the columns above)."""

    def __init__(self, pieces: W.Pieces, start: int, first: int, lengths, row: dict, rng):
        self.p, self.start, self.first, self.rng = pieces, start, first, rng
        n = self.n = len(lengths)
        self.at, self.who = slice(start, start + n * PER), slice(first, first + n)
        N = self.N = np.zeros((n, NCOL))
        s = N[:, SCALE] = np.asarray(lengths, float) / FULL
        N[:, QUICK] = 1 / np.sqrt(s)
        N[:, OWN] = np.exp(rng.normal(0, .10, n))
        N[:, GAPE] = .66
        N[:, HZ], N[:, Q], N[:, BREATH], N[:, FLICK_FOR] = .48, rng.uniform(0, 1, n), rng.uniform(0, 1, n), 1.0
        N[:, PQ:PQ + 2] = rng.uniform(0, 1, (n, 2))
        for c in (FANW, FANW + 1, FANW + 2, FAN, FAN + 1, FAN + 2, OPEN, OPEN + 1):
            N[:, c] = .5
        self.C = c = cfg(row["habits"])
        N[:, E0] = rng.uniform(*c.effort, n)
        N[:, GO_LEFT] = rng.uniform(*c.scull_for_s, n) * rng.uniform(0, 1, n)
        N[:, HOME] = rng.uniform(*c.depth, n)
        N[:, TILT] = np.radians(rng.uniform(*c.tilt_deg, n))
        own = row["swim"]
        self.beat, self.swing, self.limp, self.trim = (np.array(own[k], float) for k in ("beat", "swing", "limp", "trim_m"))
        # the body's own numbers: what does not change as the fins open and close
        z, ds = STA, np.gradient(STA)
        tall, wide = prof(TOP, z) + prof(BOT, z), 2 * prof(HALF, z)
        body = W.RHO * np.pi / 4 * tall * wide * ds
        k = {f: np.zeros(PER) for f in W.Pieces.FIELDS}
        b = slice(0, NS)
        lost = lambda m: np.concatenate([np.maximum(m[:-1] - m[1:], 0), m[-1:]])                    # noqa: E731
        k["mu"][b] = body * (1 + AXIAL)
        k["mn"][b] = np.maximum(ROUND * W.RHO * np.pi / 4 * tall ** 2 * ds - AXIAL * body, 0)
        k["mb"][b] = np.maximum(ROUND * W.RHO * np.pi / 4 * wide ** 2 * ds - AXIAL * body, 0)
        k["kn"][b], k["kb"][b] = .5 * W.RHO * CROSS * tall * ds, .5 * W.RHO * CROSS * wide * ds
        k["kt"][b] = .5 * W.RHO * FORM * np.pi / 4 * (tall * wide).max() * ds / ds.sum()
        k["sn"][b], k["sb"][b] = lost(ROUND * W.RHO * np.pi / 4 * tall ** 2), lost(ROUND * W.RHO * np.pi / 4 * wide ** 2)
        k["iroll"][b], k["kroll"][b] = body * (tall ** 2 + wide ** 2) / 16, .5 * W.RHO * .05 * (tall * wide) ** 2 / 32 * ds
        k["mu"][I_ROD], k["kn"][I_ROD], k["kb"][I_ROD] = .012, .5 * W.RHO * 1.1 * .010 * ROD_L, .5 * W.RHO * 1.1 * .010 * ROD_L
        grows = {"mu": 3, "mn": 3, "mb": 3, "kn": 2, "kb": 2, "kt": 2, "ln": 2, "lb": 2, "sn": 2, "sb": 2, "qn": 2, "iroll": 5, "kroll": 5, "lean": 0}
        for name, v in k.items():
            getattr(pieces, name)[self.at] = (s[:, None] ** grows[name] * v).ravel()
        self.mass = body.sum() * s ** 3
        self.sink = -float(own["lift_n"]) * s ** 3
        self.half = (s[:, None] * np.concatenate([prof(HALF, z), [.004, .004, .004, .004, .006, .006, .004]])).ravel()
        self.tall = (s[:, None] * np.concatenate([tall / 2, [.02, .03, .02, .02, .03, .03, .05]])).ravel()
        self.near, self.way, self.news = np.full(n, 9.0), np.zeros((n, 3)), np.zeros(4, np.int64)
        self.shape(0.0)

    @staticmethod
    def turned(rng, n, tilt=(-86, -45)):
        """How a sea that has run for hours has them: any heading, hanging head down."""
        o = np.zeros(n)
        yaw, pitch, roll = rng.uniform(0, 2 * np.pi, n), np.radians(rng.uniform(*tilt, n)), np.radians(rng.normal(0, 8, n))
        return W.rodrigues(np.stack([o, yaw, o], 1)) @ W.rodrigues(np.stack([pitch, o, o], 1)) @ W.rodrigues(np.stack([o, o, roll], 1))

    def shape(self, dt):
        p = self.p
        _shape(dt, self.N, self.start, self.beat, self.swing, self.limp, p.r, p.t, p.n, p.b, p.mu, p.mn, p.kn, p.kt, p.ln, p.sn, p.qn)

    def live(self, dt, t, swim, flow, S, room, prey, zfar, sea_face, think=True):
        """Feel, choose, act and move the fins on. flow (E, 3): the water at each piece of the whole Swim. S: the solids it feels."""
        X, R, xi = swim.X[self.who], swim.R[self.who], swim.xi[self.who]
        if think:
            _feel(X, self.N[:, SCALE], self.start, room, S, self.near, self.way)
            _think(dt, t, self.N, X, R, self.C, self.rng.random((self.n, 20)), self.near, self.way, prey, zfar, sea_face, self.news)
        _act(dt, self.N, X, R, xi, flow[self.start + 3:self.start + 3 + self.n * PER:PER], self.rng.standard_normal((self.n, 4)), self.C)
        self.shape(dt)

    def forces(self, swim, push):
        _forces(self.N, self.start, self.first, swim.R, self.p.r, self.mass, self.trim, push)

    def after(self, dt, swim, flow):
        _wash(dt, self.N, self.start, self.first, swim.R, swim.xi, self.p.r, self.p.n, flow)

    def ask(self, what) -> bool:
        """An event: one of them feels it."""
        N, i = self.N, int(self.rng.integers(self.n)) if self.n else 0
        if not self.n:
            return False
        if what == "yawn":
            N[i, YAWN_LEFT] = self.C.yawn_s
        elif what == "flick":
            N[i, FLICK_FOR] = N[i, FLICK_LEFT] = self.C.flick_for_s[1]
        elif what == "rest":
            N[i, HANG_LEFT] = self.C.rest_for_s[1]
            N[i, GO_LEFT] = N[i, HANG_LEFT] + self.C.scull_for_s[0]
        else:
            return False
        return True

    # -------------------------------------------------------------------------------- the wire: what the material and the grey film are told

    X_FIELDS = 18

    def record(self) -> dict:
        """phase the tail's wave (turns); amp its size (of 1 radian); bend the curve that steers (of .55 radian); pect the left side fin's stroke; pamp how
        hard the two work; k the tail, back and belly fan's opening (-1 shut .. 1 open); x, all -1..1: 0,1 each side fin's sweep (of 1 radian; left,
        right), 2,3 its feathering (of 1 radian), 4,5 and 6,7 the cosine and sine of the plane it rows in (left, right), 8,9 its opening (0..1),
        10 the rod's dip (of 1 radian), 11,12 how fast each fin sweeps (of 4 radians a second), 13,14,15 how far the soft rays of the tail, back and
        belly fan lean over (of .7 radian), 16 the jaw (0 shut .. 1 wide), 17 how hard it sculls (0..1)."""
        N = self.N
        c = np.column_stack([N[:, PHI], N[:, PHI + 1], N[:, PSI], N[:, PSI + 1], np.cos(N[:, PLANE]), np.cos(N[:, PLANE + 1]), np.sin(N[:, PLANE]), np.sin(N[:, PLANE + 1]),
                             N[:, OPEN], N[:, OPEN + 1], N[:, ROD], N[:, PRATE] / 4, N[:, PRATE + 1] / 4, N[:, WASHED] / .7, N[:, WASHED + 1] / .7, N[:, WASHED + 2] / .7, N[:, GAPE], N[:, EFFORT]])
        return dict(phase=N[:, Q], amp=N[:, AMP], bend=N[:, BIAS] / .55, pect=N[:, PQ], pamp=(N[:, PAMP] + N[:, PAMP + 1]) / 2 / .66, k=2 * N[:, FAN:FAN + 3] - 1, x=c)


def pose(phase, amp, bend, k, x) -> dict:
    """The record's numbers back into the pose that deep_sea_motion.Angler.points draws."""
    x = np.atleast_2d(x)
    return {"q": np.atleast_1d(phase), "amp": np.atleast_1d(amp), "bias": np.atleast_1d(bend) * .55, "fan": (np.atleast_2d(k) + 1) / 2, "phi": x[:, 0:2], "psi": x[:, 2:4],
            "plane": np.arctan2(x[:, 6:8], x[:, 4:6]), "open": x[:, 8:10], "rod": x[:, 10], "prate": x[:, 11:13] * 4, "wash": x[:, 13:16] * .7}
