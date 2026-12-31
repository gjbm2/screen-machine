"""Bodies that row and hover: fish that hang on their two side fins, turn on the spot, back away, rise and sink level, brake, and hand over to the tail
to go anywhere. Many kinds in one set of bodies, on swim.py; a kind is data (aquarium/handover/platform/fins.md has the interface, the blade's formula and
every number of a kind).

Nothing here sets a place or a speed. A fish gets what it wants (a velocity, a heading, a nose angle) only by what its body does to the water:
- its side fins, one plate each, which row: face on for the power stroke, edge on coming back (`blade`: the shader draws the same). Which way the power
  stroke goes, and how hard each side works, is all the fish chooses;
- its tail: swim.Spine's wave and its steady bend;
- its soft back and belly fins, which press one way in front and the other way behind: a couple that tips the nose and gives no push (`soft`), as strong as
  their area and the speed they wave at allow.

One loop, `_reflex`, is what every fish does with these, from what it felt about a tenth of a second ago. A fin that answered the last step's movement would
buzz: every effort goes through two short lags, and every rate that is felt through one. From kelp_body.py, home_reef_core.py, cichlid_motion.py,
goldfish_motion.py and planted_motion.py: each had a part of this.
"""
from __future__ import annotations

import math
from typing import NamedTuple

import numpy as np

from aquarium.service.world import swim as W
from aquarium.service.world.solids import fast_for, part

fast = fast_for(__file__, "solids.py")


class Coarse(W.Spine):
    """swim.Spine with its middle line walked in 16 steps, not 64: a small fish's line, at a quarter of the cost."""
    GRID = np.linspace(0, 1, 17)


STATIONS = Coarse.GRID[::2]
NS = len(STATIONS)
WINGS, SIDE, EXTRA = NS, NS + 2, NS + 4       # a fish's pieces: its stations; a pair of fixed fins (they keep its back up); the pair that rows; then a kind's own
FRONT, REAR = 3, 6                            # the stations its soft fins press at

FEEL = 0.10                                   # seconds: how late it feels its own speed and heading while it hovers (its tail quiet)
EFFORT = 0.055                                # seconds, twice over: how late a side fin's effort follows the wish
MUSCLE = 0.05                                 # seconds: how late a bend, an arch or a lean follows
CALM = 0.5                                    # radians: a heading asked no further than this off the nose is turned to by the fins, with no beat of the tail
LEAD = 0.13                                   # seconds of its own turning it allows for when it stops a turn
SLACK = 0.10                                  # radians off its heading that it lets be
TIPS = 25.0                                   # how briskly a body corrects its nose, a second squared
FAN = 0.3                                     # the effort with which a hovering fish fans its side fins: no push, but never still

# a kind's numbers for the reflex, and what they are when a row leaves them out. Speeds in body lengths a second
NUMBERS = dict(pace=1.0, cruise=1.5, fastest=5.0, stride=0.55, turn=2.5, snap=8.0, settle=3.0, bend_most=1.5, nimble=8.0, steep=0.75, idle_amp=0.0, idle_hz=2.0,
               flick_amp=0.0, flick_hz=5.0, curl=1.6, amp_most=1.0, ease=0.45, arch_most=0.12, lean_most=0.35, row_hz=4.5, roll=2.0, rolling=0.25, surge=2.5, rise=2.0,
               own_tail=0.0, pull=1.0, follow=0.5)
COL = {k: i for i, k in enumerate(NUMBERS)}
# the blade's numbers, a row a kind
BLADE = dict(swing=0.6, back=0.66, droop=0.5, fold=1.35, apart=0.0, power=0.42)


class Asked(NamedTuple):                      # what the scene writes
    want: np.ndarray
    face: np.ndarray
    tip: np.ndarray
    urgent: np.ndarray
    stay: np.ndarray
    coast: np.ndarray
    still: np.ndarray
    spread: np.ndarray
    folded: np.ndarray


class Now(NamedTuple):                        # what each fish feels and does, a line a fish
    fwd: np.ndarray         # (n, 3) its nose, its velocity through the water, its turning rates (nose up, to the left, right side up), as it feels them
    vel: np.ndarray
    rates: np.ndarray
    tail: np.ndarray        # 0 it rows .. 1 it swims by its tail
    ask: np.ndarray         # (n, 4) side fins: left forward, left up, right forward, right up: meant, and made (two lags)
    cmd: np.ndarray
    fan: np.ndarray
    brake: np.ndarray
    couple: np.ndarray      # its soft fins' press, -1..1: nose up
    wing: np.ndarray        # (n, 2) its fixed fins' angles, left and right
    phase: np.ndarray       # the tail
    hz: np.ndarray
    amp: np.ndarray
    bend: np.ndarray
    arch: np.ndarray
    lean: np.ndarray
    more: np.ndarray        # what it has learnt of the bend a turn needs
    pect: np.ndarray        # the side fins' stroke
    work: np.ndarray        # how hard they work, the fanning included
    turn_ask: np.ndarray    # for a kind whose tail is its own: how it wants to turn, push and tip
    go_ask: np.ndarray
    tip_ask: np.ndarray


# ------------------------------------------------------------------------------------------------------------------ the blade

@part
def smooth(q):
    q = min(max(q, 0.0), 1.0)
    return q * q * (3 - 2 * q)


@part
def lerp(a, b, q):
    return a + (b - a) * q


@part
def blade(p, side, forward, up, work, brake, swing, back, droop, fold, apart, power):
    """Where a side fin is, from its stroke and its effort: (a, how far it is swept back from straight out; d, how far it droops; f, how its face is
    turned from facing its own backward sweep). THE LAW: the shader draws exactly this, and fins.md writes it out. Change both or neither."""
    p = (p + apart * side) % 1.0
    m = min(math.sqrt(forward * forward + up * up), 1.0)
    line = .5 * math.atan2(2 * forward * up, forward * forward - up * up + .01)       # the line it rows along: 0 fore and aft, a quarter turn up and down
    push = forward * math.cos(line) + up * math.sin(line)                             # how hard along it, with its sign
    if p < power:                                                                     # -1 to 1 on the power stroke, and back
        wave = -math.cos(math.pi * p / power)
    else:
        wave = math.cos(math.pi * (p - power) / (1 - power))
    if p < .045:                                                                      # 0 face on, the power stroke; 1 edge on, coming back; it turns over
        edge = 1 - smooth(p / .09 + .5)                                               # at the two ends of the stroke, where it is nearly still
    elif p > .955:
        edge = 1 - smooth((p - 1) / .09 + .5)
    else:
        edge = smooth((p - power) / .09 + .5)
    w = smooth(m / .15)                                                               # with nothing to push for it only fans, half turned
    fan = min(max(work - m, 0.0), .3)
    open_ = smooth(work / .25)                                                        # with nothing to do at all it lies back along the flank
    on = open_ * (1 - brake)
    r = 1.05 * push / math.sqrt(abs(push) + .1) * wave                                # push goes as the stroke squared
    a = lerp(lerp(fold, back, open_), .14, brake) + on * swing * (r * math.cos(line) - fan * math.cos(2 * math.pi * p))
    d = lerp(lerp(.3 * droop, droop, open_), -.2, brake) + on * swing * r * math.sin(line)
    f = on * (line + math.pi / 2 * (edge * w + .5 * (1 - w))) - .5 * brake * up
    return min(max(a, -.45), 1.5), min(max(d, -.6), 1.4), f


@part
def blade_axes(side, a, d, f):
    """Along the fin (root to tip) and its face's normal, in the frame of the body where it is rooted (right, up, tail)."""
    s = -1.0 if side == 0 else 1.0
    ca, sa, cd, sd, cf, sf = math.cos(a), math.sin(a), math.cos(d), math.sin(d), math.cos(f), math.sin(f)
    return s * ca * cd, -sd, sa * cd, -s * (cf * sa + sf * ca * sd), -sf * cd, cf * ca - sf * sa * sd


@fast
def _blades(first, start, per, at, arm, B, cmd, work, brake, pect, kn0, mn0, pr, pt, pn, pb, kn, mn):
    """The side fins' pieces now, of the fish of one kind: a plate each, on an arm from the root where swim.Spine has just put it."""
    for f in range(arm.shape[0]):
        i = first + f
        j = start + f * per + at
        for side in range(2):
            e = start + f * per + SIDE + side
            a, d, turn = blade(pect[i], side, cmd[i, 2 * side], cmd[i, 2 * side + 1], work[i], brake[i], B[0], B[1], B[2], B[3], B[4], B[5])
            ex, ey, ez, nx, ny, nz = blade_axes(side, a, d, turn)
            for q in range(3):
                along, face = pn[j, q] * ex + pb[j, q] * ey + pt[j, q] * ez, pn[j, q] * nx + pb[j, q] * ny + pt[j, q] * nz
                pb[e, q], pn[e, q] = along, face
                pr[e, q] += arm[f] * along
            pt[e, 0] = pn[e, 1] * pb[e, 2] - pn[e, 2] * pb[e, 1]
            pt[e, 1] = pn[e, 2] * pb[e, 0] - pn[e, 0] * pb[e, 2]
            pt[e, 2] = pn[e, 0] * pb[e, 1] - pn[e, 1] * pb[e, 0]
            out = max(smooth(work[i] / .25), brake[i], .03)                # laid back along the flank it is out of the water's way: no paddle, for any flow
            kn[e], mn[e] = kn0[f, side] * out, mn0[f, side] * out


# ------------------------------------------------------------------------------------------------------------------ what a fish does

@part
def _clip(v, lo, hi):
    return lo if v < lo else hi if v > hi else v


@part
def _wrap(a):
    return (a + math.pi) % (2 * math.pi) - math.pi


@part
def _toward(v, to, late, most):
    """A muscle's answer: late, and no faster than it can."""
    return v + _clip((to - v) * late, -most, most)


@fast
def _reflex(dt, fresh, K, kind, L, quick, tips, R, xi, flow, A, N):
    """What every fish does with its fins, tail and soft fins to get what it wants. Slower than its rowing pace it rows; faster, or frightened, its tail
    takes over (`tail` 0..1) and the side fins lie back."""
    late, e_late, m_late = min(dt / W.LAG, 1.0), min(dt / EFFORT, 1.0), min(dt / MUSCLE, 1.0)
    for i in range(L.shape[0]):
        k, Li = kind[i], L[i]
        pace, cruise, fastest = K[k, C_pace] * Li, K[k, C_cruise] * Li, K[k, C_fastest] * Li
        beating = min(N.tail[i] + min(N.amp[i], 1.0) * .5, 1.0)
        # what it feels: its nose and its speed evened out over a beat when its tail beats, its turning a tenth of a second late
        q = 1.0 if fresh else _clip(dt * ((1 - beating) / FEEL + beating * max(N.hz[i], 2.0)), 0.0, 1.0)
        n = 0.0
        for a in range(3):
            N.fwd[i, a] += (-R[i, a, 2] - N.fwd[i, a]) * q
            N.vel[i, a] += (xi[i, a] - flow[i, a] - N.vel[i, a]) * q
            n += N.fwd[i, a] ** 2
            raw = R[i, 0, a] * xi[i, 3] + R[i, 1, a] * xi[i, 4] + R[i, 2, a] * xi[i, 5]
            N.rates[i, a] += (raw - N.rates[i, a]) * (1.0 if fresh else late)
        n = math.sqrt(n)
        fx, fy, fz = N.fwd[i, 0] / n, N.fwd[i, 1] / n, N.fwd[i, 2] / n
        N.fwd[i, 0], N.fwd[i, 1], N.fwd[i, 2] = fx, fy, fz
        vx, vy, vz = N.vel[i, 0], N.vel[i, 1], N.vel[i, 2]
        through = vx * fx + vy * fy + vz * fz                               # its speed through the water along its nose
        pitch, roll = math.asin(_clip(-R[i, 1, 2], -1.0, 1.0)), math.asin(_clip(R[i, 1, 0], -1.0, 1.0))
        turning = -N.rates[i, 1]                                            # to the right

        # what it wants
        wx, wy, wz = A.want[i, 0], A.want[i, 1], A.want[i, 2]
        ws = math.sqrt(wx * wx + wz * wz)
        w3 = math.sqrt(ws * ws + wy * wy)
        urg = _clip(A.urgent[i], 0.0, 1.0)
        stay, coast, folded = A.stay[i], A.coast[i], A.folded[i]
        still = A.still[i] or folded
        to = A.face[i] if (stay or ws < .12 * pace) else math.atan2(wx, -wz)
        err = _wrap(to - math.atan2(fx, -fz))
        if still:
            err = 0.0
        ahead = math.cos(err)
        steep = K[k, C_steep]
        swims = min(w3, ws / math.cos(steep))                               # what of it a tail can do: a way steeper than it can point itself is rowed
        tail = 0.0
        if not stay and not still:
            tail = max(_clip((swims - .85 * pace) / (.4 * pace), 0.0, 1.0), urg if swims > .4 * pace else 0.0) * _clip((ahead + .1) / .5, 0.0, 1.0)
        N.tail[i] += (tail - N.tail[i]) * min(dt / (.05 if urg > .5 else .15), 1.0)
        tail = N.tail[i]
        rows = 1 - tail

        # turning. A little off, its fins row against each other; far off, the body bends toward the way and the tail beats it round
        most = K[k, C_turn] + (K[k, C_snap] - K[k, C_turn]) * max(urg, 0.0)
        spin = _clip(K[k, C_settle] * (1 + urg) * err, -most, most)
        coming = err - LEAD * turning                                       # where it will still have to turn, as fast as it turns now
        far = _clip((abs(coming) - SLACK) / .35, 0.0, 1.0) * rows
        snap = _clip((abs(err) - .5) / .7, 0.0, 1.0)
        twist = _clip(2.2 * (spin - turning) / K[k, C_turn], -1.0, 1.0) * rows

        # along its nose, and along its own up: its fins row in the body's frame, so a fish with its nose down rows down by rowing forward
        along = wx * fx + wy * fy + wz * fz
        if not stay:
            along = max(along, -.2 * ws)
        ux, uy, uz = R[i, 0, 1], R[i, 1, 1], R[i, 2, 1]
        lift = wx * ux + wy * uy + wz * uz if stay else wy * uy             # (off its way it turns; it does not slide there)
        rising = vx * ux + vy * uy + vz * uz
        go = K[k, C_surge] * (along - through) / pace + .5 * along / pace
        if coast:
            go = max(go, 0.0)
        up = K[k, C_rise] * (lift - rising) / (.5 * pace) + .4 * lift / pace
        flick = K[k, C_flick_amp] * (.45 + .55 * max(snap, urg)) * math.sqrt(far)
        go = _clip(go, -1.0, 1.0) * (1 - .6 * abs(twist))
        go -= K[k, C_pull] * flick * _clip(1.4 - along / pace, 0.0, 1.0) * _clip(1 + 4 * through / pace, 0.0, 1.0)    # both fins hold it back, so that
        go, up = _clip(go, -1.0, 1.0) * rows, _clip(up, -1.0, 1.0) * rows   # the beat turns it and does not carry it off
        lev = K[k, C_roll] * roll + K[k, C_rolling] * N.rates[i, 2]         # its back up comes first, before anything else the fins do
        dead = .25 * tail
        lev = _clip(lev - _clip(lev, -dead, dead), -.8, .8)
        brake = _clip((through - max(along, 0.0)) / pace / .4 - .7, 0.0, 1.0) * rows * (1 - .8 * abs(twist)) * (1 - .5 * far)
        brake *= _clip(through / (1.2 * Li), 0.0, 1.0)                      # held out they stop a fast fish; a slow one stops sooner by rowing back
        if coast:
            brake = 0.0
        brake = max(brake, _clip(A.spread[i], 0.0, 1.0))
        if still:
            go = up = twist = 0.0                                           # it goes nowhere of itself; its fins go on fanning and keep it upright
        if folded:
            lev = brake = 0.0
        N.brake[i] = _toward(N.brake[i], brake, e_late, 8 * dt)
        room = 1 - abs(lev)
        big = max(math.sqrt((abs(go) + abs(twist)) ** 2 + up * up), 1.0)
        go, up_, tw = go / big, up / big * room, twist / big
        w0, w1, w2, w3_ = go + tw, up_ + lev, go - tw, up_ - lev
        for a in range(4):
            N.ask[i, a] += ((w0, w1, w2, w3_)[a] - N.ask[i, a]) * e_late
            N.cmd[i, a] += (N.ask[i, a] - N.cmd[i, a]) * e_late
        fan = 0.0 if folded else FAN * rows * (0.0 if coast and through > .4 * pace else 1.0)
        N.fan[i] += (fan - N.fan[i]) * min(dt / .3, 1.0)
        effort = max(math.sqrt(N.cmd[i, 0] ** 2 + N.cmd[i, 1] ** 2), math.sqrt(N.cmd[i, 2] ** 2 + N.cmd[i, 3] ** 2))
        N.work[i] = min(max(effort, N.fan[i]), 1.0)
        N.pect[i] += K[k, C_row_hz] * quick[i] * (.5 + .5 * min(effort, 1.0)) * dt

        # the tail: its idle waddle; a turn on the spot; a cruise, a dart
        quiet = 0.0 if folded else 1.0
        # (an own tail is asked, below, and this one is not there)
        fast_ = _clip(swims * (1 + .9 * (swims - through) / max(swims, .3 * pace)), .3 * cruise, (1.2 + .7 * urg) * fastest)     # harder while it is short of it
        hz_tail = fast_ / (K[k, C_stride] * Li)
        amp_tail = 0.0 if through > 1.25 * max(swims, .2 * pace) else K[k, C_ease] + (1 - K[k, C_ease]) * _clip(swims / cruise, 0.0, 1.0) * (1 + .3 * urg)
        flick_hz = K[k, C_flick_hz] * quick[i] * (.6 + .4 * snap + .7 * urg)
        amp_row = max(K[k, C_idle_amp] * quiet, flick)
        hz_row = K[k, C_idle_hz] * quick[i] if flick < K[k, C_idle_amp] else flick_hz
        hurry = urg > .5 and (tail > .3 or far > .3)
        amp = _clip(max(amp_row * rows, amp_tail * tail), 0.0, K[k, C_amp_most])
        N.amp[i] = _toward(N.amp[i], amp, 1.0, (25.0 if hurry else 5.0 + 10.0 * snap * far) * dt)
        hz = hz_row * rows + hz_tail * tail
        N.hz[i] += (hz - N.hz[i]) * min(dt / (.03 if hurry else .06 if far > .3 else .15), 1.0)
        N.phase[i] += N.hz[i] * dt
        # the spine's bend: on its way, the bend that a path's curve needs, corrected by what it feels; on the spot, toward where it wants to look
        per = Li / max(through, .3 * cruise)
        N.more[i] = _clip(N.more[i] + .5 * (spin - turning) * per / 1.2 * dt, -.5, .5) * (1.0 if tail > .5 else 0.0)
        bend = tail * (spin * per / 1.2 + N.more[i]) + rows * K[k, C_curl] * (1 + .5 * snap) * coming * far
        bend = _clip(bend, -K[k, C_bend_most], K[k, C_bend_most])
        N.bend[i] = _toward(N.bend[i], bend, m_late, K[k, C_nimble] * (1 + urg + snap) * dt)

        # its nose: where it is asked while it hangs, along its path under way. Its soft fins tip it; under way the tail fin's lean and a little arch as well
        climb = _clip(math.atan2(wy, max(ws, .5 * pace)), -steep, steep)
        under = max(tail, 0.0 if stay else K[k, C_follow] * _clip(1.5 * w3 / pace, 0.0, 1.0))
        meant = lerp(A.tip[i], climb, under)
        off = meant - pitch
        ask = _clip(tips[i, 0] * (off - .25 * N.rates[i, 0]) + tips[i, 1] * math.sin(meant), -1.0, 1.0) * quiet
        N.couple[i] = _toward(N.couple[i], ask, m_late, 8 * dt)
        straight = 1 - .8 * _clip(abs(N.bend[i]) - .4, 0.0, 1.0)            # a leaning tail on a bent body rolls it over
        lean = _clip(1.2 * off - .12 * N.rates[i, 0], -K[k, C_lean_most], K[k, C_lean_most]) * straight
        N.lean[i] = _toward(N.lean[i], lean, m_late, 6 * dt)
        N.arch[i] = _toward(N.arch[i], _clip(.4 * off, -K[k, C_arch_most], K[k, C_arch_most]) * straight, m_late, 3 * dt)
        tilt = _clip(1.6 * roll + .4 * N.rates[i, 2], -.45, .45)
        N.wing[i, 0] = _toward(N.wing[i, 0], tilt, m_late, 9.0)
        N.wing[i, 1] = _toward(N.wing[i, 1], -tilt, m_late, 9.0)

        N.turn_ask[i] = _clip(coming / .5, -1.0, 1.0) * (1.0 if abs(coming) > SLACK else 0.0)
        N.go_ask[i] = _clip((.8 * max(ws * ahead, 0.0) + 1.5 * (ws * ahead - through)) / fastest, 0.0, 1.0) if not (stay or still) else 0.0
        N.tip_ask[i] = ask


# the reflex's columns as plain numbers, so that the loop above reads them by name
for _k, _i in COL.items():
    globals()["C_" + _k] = _i


@fast
def _couple(R, couple, power, owner_first, push):
    """What tips a fish on the spot, as its own fins do it: the soft back and belly fins press the rear body one way and the front the other."""
    for i in range(couple.shape[0]):
        f = couple[i] * power[i]
        for q in range(3):
            push[owner_first[i] + FRONT, q] += f * R[i, q, 1]
            push[owner_first[i] + REAR, q] -= f * R[i, q, 1]


class Group:
    """The fish of one kind: `who` a slice of the bodies, `row` the scene's, `extra` (m, 2 pairs) the numbers of a kind's own pieces, `mem` its own arrays."""

    def __init__(self, row, first, m, start, per, L):
        self.row, self.first, self.m, self.start, self.per, self.L = row, first, m, start, per, L
        self.who = slice(first, first + m)
        self.at = slice(start, start + m * per)
        self.extra = start + np.arange(m)[:, None] * per + np.arange(EXTRA, per)[None]
        self.mem, self.own, self.spine = {}, None, None


class Bodies:
    """All the rowing fish of a world. `rows`: the scene's species, in order (each with "count" and "body"); `lengths` (n,) metres; `X` (n, 3),
    `yaw` (n,): where each begins. `own`: {name: a kind's own code} (fins.md)."""

    def __init__(self, rows: list[dict], lengths, X, yaw, seed: int = 0, own: dict | None = None, rho: float = W.RHO):
        L = self.L = np.array(lengths, float)
        n = self.n = len(L)
        counts = [int(r["count"]) for r in rows]
        assert sum(counts) == n, "a length for every fish"
        own = {r.get("name", k): (own or {}).get(r.get("name", k)) for k, r in enumerate(rows)}
        kinds = [own[r.get("name", k)]() if own[r.get("name", k)] else None for k, r in enumerate(rows)]
        pers = [EXTRA + 2 * (o.pairs if o else 0) for o in kinds]
        self.kind = np.repeat(np.arange(len(rows)), counts)
        self.p = W.Pieces(np.repeat(np.arange(n), np.repeat(pers, counts)))
        E = len(self.p.owner)
        self.tilts = True                                                       # it turns a wanted velocity to the body as it lies by itself (life.give asks)
        self.first_piece = np.ascontiguousarray(self.p.first, np.int64)
        self.K, self.B = np.zeros((len(rows), len(COL))), np.zeros((len(rows), len(BLADE)))
        self.half, self.tall = np.zeros(E), np.zeros(E)
        self.mass, self.quick, self.power, self.upright, sink = np.zeros(n), np.ones(n), np.zeros(n), np.zeros(n), np.zeros(n)
        self.groups: list[Group] = []
        first = start = 0
        for k, (row, m, per, o) in enumerate(zip(rows, counts, pers, kinds)):
            body, side = row["body"], row["body"]["side"]
            g = Group(row, first, m, start, per, L[first:first + m])
            unknown = set(body.get("does", {})) - set(COL)
            assert not unknown, f"{row.get('name')}: no such numbers {unknown}"
            self.K[k] = [float(body.get("does", {}).get(name, v)) for name, v in NUMBERS.items()]
            self.B[k] = [float(side.get(name, v)) for name, v in BLADE.items()]
            out = np.asarray(body["outline"], float)
            at = lambda c, s=STATIONS: np.interp(s, out[:, 0], c)                        # noqa: E731
            top, low, wide, soft = (at(out[:, c]) for c in (1, 2, 3, 4))
            ends = float(body.get("tail_from", .78))
            wing = body.get("wings", {})
            wa = float(wing.get("area", .008))
            ws = float(wing.get("at", .42))
            hang = [(ws, at(out[:, 3], ws) / 2 + .4 * math.sqrt(2 * wa), -.6 * at(out[:, 2], ws), wa, 2.0),
                    (side["at"], at(out[:, 3], side["at"]) / 2, side["up"], side["area"], 0.0)]
            hang += [(float(s), 0.0, 0.0, 0.0, 0.0) for s in (o.at if o else ())]
            g.spine = sp = Coarse(self.p, g.at, m, g.L, body["swing"], float(body["pivot"]), float(body["wave"]), STATIONS, top + low + soft, wide,
                                  top + low, density=float(body.get("density", 1.0)), drag=float(body["drag"]), cross=float(body.get("cross", 1.0)), fins=hang,
                                  tail_from=ends, edge=float(body.get("edge", .8)))
            sp.shape()
            idx = start + np.arange(m)[:, None] * per + SIDE + np.arange(2)[None]
            area, long = side["area"] * g.L[:, None] ** 2, side["long"] * g.L[:, None]
            chord = area / (.7 * long)
            p = self.p
            p.kn[idx], p.kb[idx], p.kt[idx], p.ln[idx], p.lb[idx] = .5 * rho * side["drag"] * area, 0.0, .5 * rho * .04 * area, 0.0, 0.0
            p.mn[idx] = .6 * rho * np.pi / 4 * chord ** 2 * long               # a short rounded leaf carries six tenths of a long strip's water
            p.mu[idx] = rho * area * .004 * g.L[:, None]
            g.kn0, g.mn0, g.arm = p.kn[idx].copy(), p.mn[idx].copy(), np.full(m, .6 * side["long"]) * g.L
            who = g.who
            self.mass[who] = sp.mass
            mean = float(body.get("at_length", g.L.mean() if m else 1.0))     # the rates in the row are for this length; a smaller fish is quicker
            self.quick[who] = np.sqrt(mean / g.L)
            s = body.get("soft", {})
            arm = (STATIONS[REAR] - STATIONS[FRONT]) * g.L
            press = .5 * rho * 1.2 * float(s.get("area", .03)) * g.L ** 2 * (float(s.get("speed", 1.5)) * g.L) ** 2       # newtons, at the ends of `arm`
            self.power[who] = press * float(s.get("arm", .375)) * g.L / arm
            self.upright[who] = sp.mass * W.G * float(body.get("upright", .004)) * g.L
            sink[who] = sp.mass * W.G * float(body.get("heavy", 0.0))
            flesh = np.where(STATIONS <= ends, np.maximum(top, low), .3 * (top + low + soft))
            pad = np.zeros(per - NS)
            self.half[g.at] = (np.concatenate([np.maximum(wide / 2, .004), pad])[None] * g.L[:, None]).ravel()
            self.tall[g.at] = (np.concatenate([flesh, pad])[None] * g.L[:, None]).ravel()
            g.own = o
            self.groups.append(g)
            first, start = first + m, start + m * per
        # how it tips: with what share of its soft fins' press for each radian it is off, and what share holds it there against its own uprightness. The first is
        # held down to what a body that feels a tenth of a second late can bear: more, and it nods for ever after every hard turn
        turns = np.bincount(self.p.owner, (self.p.mu + self.p.mb) * self.p.r[:, 2] ** 2 + self.p.mu * self.p.r[:, 1] ** 2, n)
        most = np.maximum(self.power * (STATIONS[REAR] - STATIONS[FRONT]) * L / turns, 1e-6)                      # radians a second, each second
        self.tips = np.stack([np.minimum(TIPS / most, 2.2), self.upright / turns / most], 1)
        yaw = np.array(yaw, float)
        c, s, z, one = np.cos(yaw), np.sin(yaw), np.zeros(n), np.ones(n)
        R = np.stack([np.stack([c, z, -s], 1), np.stack([z, one, z], 1), np.stack([s, z, c], 1)], 1)
        self.swim = W.Swim(self.p, X, R, sink=sink, righting=self.upright)
        self.X, self.R, self.xi = self.swim.X, self.swim.R, self.swim.xi
        z = lambda *sh: np.zeros((n, *sh))                                                  # noqa: E731
        self.asked = Asked(z(3), yaw.copy(), z(), z(), np.zeros(n, bool), np.zeros(n, bool), np.zeros(n, bool), z(), np.zeros(n, bool))
        self.want, self.face, self.tip, self.urgent, self.stay, self.coast, self.still, self.spread, self.folded = self.asked
        self.rests = np.zeros(n, bool)                                                      # go_to: it is at its place
        rng = np.random.default_rng([seed, 5])
        self.now = Now(z(3), z(3), z(3), z(), z(4), z(4), np.full(n, FAN), z(), z(), z(2), rng.uniform(0, 1, n), np.full(n, 2.0), z(), z(), z(), z(), z(),
                       rng.uniform(0, 1, n), np.full(n, FAN), z(), z(), z())
        self.turn_ask, self.go_ask, self.tip_ask = self.now.turn_ask, self.now.go_ask, self.now.tip_ask
        self.now.fwd[:] = -R[:, :, 2]                                                   # (a mind may ask before the first step)
        self.fwd, self.vel = self.now.fwd, self.now.vel                                 # as each feels them, evened out over a beat: for a mind to read
        self.fresh, self._none, self._push = True, z(3), np.zeros((E, 3))
        for g in self.groups:
            if g.own:
                g.own.begin(self, g)
        self._shape(0.0)

    def _shape(self, dt):
        N, p = self.now, self.p
        for k, g in enumerate(self.groups):
            sp, who = g.spine, g.who
            sp.phase[:], sp.amp[:], sp.bend[:], sp.arch[:], sp.lean[:] = N.phase[who], N.amp[who], N.bend[who], N.arch[who], N.lean[who]
            sp.fin[:, 0] = N.wing[who]
            if self.K[k, COL["own_tail"]]:
                sp.amp[:] = 0.0
            sp.shape()
            if g.own and hasattr(g.own, "blade"):
                g.own.blade(self, g, dt)
            else:
                _blades(g.first, g.start, g.per, int(sp.fin_at[1]), g.arm, self.B[k], N.cmd, N.work, N.brake, N.pect, g.kn0, g.mn0, p.r, p.t, p.n, p.b, p.kn, p.mn)
            if g.own:
                g.own.shape(self, g, dt)

    def step(self, dt: float, water=None, push=None) -> None:
        """`water`: the current at every body (n, 3), or at every piece (E, 3), or None. `push`: newtons on the pieces (solids.Touch.press)."""
        flow = self._none if water is None else np.ascontiguousarray(water, float)
        at_pieces = len(flow) == len(self.p.owner) and len(flow) != self.n
        felt = flow[self.first_piece + FRONT] if at_pieces else flow
        _reflex(dt, self.fresh, self.K, self.kind, self.L, self.quick, self.tips, self.R, self.xi, felt, self.asked, self.now)
        self.fresh = False
        self._shape(dt)
        if push is None:
            push = self._push
            push[:] = 0.0
        _couple(self.R, self.now.couple, self.power, self.first_piece, push)
        across = None if water is None else flow if at_pieces else flow[self.p.owner]
        self.swim.step(dt, water=None if across is None else (lambda at: across), push=push)

    # -- a mind for a scene or a test that has none

    def go_to(self, place, face=None, pace=1.0, who=slice(None)) -> np.ndarray:
        """Turns places (n, 3) into `want`, `face` and `stay`: at it, it holds; close by but beside it, it rows itself round first; just behind it, it backs;
        further off it swims at it. `face`: the heading to keep there (nan: as it comes). -> how far each still has to go, metres."""
        d = np.asarray(place, float) - self.X[who]
        L, fwd, K = self.L[who], self.now.fwd[who], self.K[self.kind[who]]
        ws, wc = np.hypot(d[:, 0], d[:, 2]), np.linalg.norm(d, axis=1)
        yaw = np.arctan2(fwd[:, 0], -fwd[:, 2])
        side = (np.arctan2(d[:, 0], -d[:, 2]) - yaw + np.pi) % (2 * np.pi) - np.pi
        off = np.abs(side)
        speed = np.minimum(.5 * K[:, COL["settle"]] * np.maximum(wc - .04 * L, 0), pace * K[:, COL["cruise"]] * L)
        self.want[who] = d / np.maximum(wc, 1e-9)[:, None] * speed[:, None]
        held, was = self.stay[who], self.rests[who]
        rests = ws < np.where(was, .55, .3) * L                                         # there, or right over or under it
        back = ~rests & (off > 2.3) & (ws < .9 * L)
        turns = ~rests & ~back & (ws < 1.2 * L) & (off > np.where(held, .35, .8))
        self.rests[who], self.stay[who] = rests, rests | back | turns
        to = np.full(len(L), np.nan) if face is None else np.broadcast_to(np.asarray(face, float), (len(L),))
        begins = (rests & ~was) | (back & ~held)
        keeps = np.where(begins, yaw - .2 * self.now.rates[who, 1], self.face[who])     # where its turning will have carried it
        # a heading asked far off its nose is a beat of the tail and carries it most of its own length: near its place it would turn, overshoot and turn again.
        # Asked a little ahead of the nose, its fins alone turn it, where it is
        turned = np.where(turns, side, (to - yaw + np.pi) % (2 * np.pi) - np.pi)
        self.face[who] = np.where(turns | (rests & ~np.isnan(to)), yaw + np.clip(turned, -CALM, CALM), keeps)
        return wc

    # -- for the wire, the films and the checks

    def state(self, who=slice(None)) -> dict:
        """The record's numbers (fins.md): as `base.write_bodies` takes them."""
        N, c, k = self.now, self.now.cmd[who], self.kind[who]
        return {"phase": N.phase[who], "amp": N.amp[who] / self.K[k, COL["amp_most"]], "bend": N.bend[who] / np.maximum(self.K[k, COL["bend_most"]], 1e-6),
                "pect": N.pect[who], "pamp": N.work[who], "k": np.stack([c[:, 0], c[:, 2], .5 * (c[:, 1] + c[:, 3])], 1),
                "x": np.stack([.5 * (c[:, 1] - c[:, 3]), N.brake[who]], 1)}

    def controls(self) -> np.ndarray:
        """What each body's reflexes move (n, 12): the four efforts, the brake, the couple, the bend, the lean, the arch, the two wings, the tail's swing."""
        N = self.now
        return np.concatenate([N.cmd, np.stack([N.brake, N.couple, N.bend, N.lean, N.arch], 1), N.wing, N.amp[:, None]], 1)

    def lines(self) -> np.ndarray:
        """(n, 17, 3): every body's middle line now in the world, snout to tail tip."""
        out = np.zeros((self.n, 17, 3))
        for g in self.groups:
            x, y, z, _, _ = g.spine.line()
            out[g.who] = np.einsum("bij,bkj->bki", self.R[g.who], np.stack([x, y, z], 2) * g.L[:, None, None]) + self.X[g.who, None, :]
        return out


def chatter(log, least=1e-5) -> np.ndarray:
    """`log` (steps, ...): the share of steps in which each control turns back on what it did the step before. Over a tenth or two is a reflex that shakes."""
    d = np.diff(np.asarray(log, float), axis=0)
    size = np.ptp(np.asarray(log, float), axis=0)
    back = (d[1:] * d[:-1] < 0) & (np.minimum(np.abs(d[1:]), np.abs(d[:-1])) > least * np.maximum(size, 1e-9))
    return back.mean(0)
