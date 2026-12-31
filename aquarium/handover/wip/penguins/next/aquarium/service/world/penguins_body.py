"""A Humboldt penguin as a body that swims only by what its own wings, feet, neck and trunk do to the water (swim.py, imported). Nothing here sets
where a bird is or how fast it goes. The motion stage's model (aquarium/handover/wip/penguins/motion.md: what was learnt, judged beside the film),
its loops compiled so that a whole pool of birds fits in a tick. aquarium/tools/penguins_motion.py draws and checks one bird of it alone.

What the bird is: a buoyant, stiff spindle rowed by two flat blades.
- `Birds`: the adapter for swim.Pieces. Each bird is PER pieces, rewritten every step from the shape it makes: the body, NS stations along a middle
  line that is straight at rest and bends in the neck, the trunk and at the tail (a look, a curl); each wing, STRIPS flat lifting plates on a shoulder
  hinge (flap, sweep, twist; the tip lags the root); each foot, one webbed plate on a leg.
- `Reflex`: what a bird does with that body to get what it wants (a turn, a speed, a climb; or to stay afloat). It beats whole beats while it is
  slower than it wants and holds its wings when it is not: bursts and glides are the result. It steers with its head first.
- `to_record`, `from_record`: the pose as the numbers that go to Unreal, and back (the grey film is drawn from what is sent).

A pool may hold more birds than swim: `n` birds have a pose and feelings each; the pieces of a Swim are those of the birds in `who`, in that order.

Metres, seconds, radians. A bird's axes are swim.py's: columns right, up, tail; the bill points to -z of the body. Numbers marked GUESS are that.
"""
from __future__ import annotations

import math
from typing import NamedTuple

import numpy as np

from aquarium.service.world import swim as W
from aquarium.service.world.solids import fast_for

fast = fast_for(__file__)

# ------------------------------------------------------------------------------------------------------------- the bird's shape
LEN = 0.65                                    # bill tip to tail tip
# the outline, measured on the film's side-on frame (0:50, the floating bird) and photographs 1 and 2: along (0 bill tip .. 1 tail tip), height,
# width, in lengths. A plump oval with a real head: the deepest part behind the middle, a blunt rear.
OUTLINE = np.array([
    (.000, .026, .014), (.040, .044, .028), (.085, .056, .040), (.100, .108, .088), (.130, .136, .108), (.170, .142, .114), (.210, .138, .116),
    (.260, .158, .140), (.320, .195, .172), (.380, .228, .200), (.440, .258, .228), (.550, .280, .250), (.670, .272, .243), (.790, .235, .210),
    (.850, .200, .178), (.910, .150, .130), (.955, .095, .085), (.985, .045, .055), (1.00, .014, .035)])


def SAG(tall):
    """The belly is fuller than the back: each section's middle, down."""
    return -.16 * np.clip(np.asarray(tall) - .12, 0, None) * LEN


STA = np.array([.03, .10, .17, .25, .34, .44, .54, .64, .74, .84, .93, .99])          # the body's pieces
NS = len(STA)
_E = np.concatenate([[0.0], (STA[1:] + STA[:-1]) / 2, [1.0]])
DS = np.diff(_E)
TALL, WIDE = (np.interp(STA, OUTLINE[:, 0], OUTLINE[:, k]) for k in (1, 2))
FULL = .62                                    # how much of its ellipse's box a section's flesh fills. With it the bird moves 5.2 kg (a Humboldt: 4 to 5)
PIVOT = float((TALL * WIDE * DS * STA).sum() / (TALL * WIDE * DS).sum())              # the middle of its bulk: the frame's origin
BUOY = 9.0                                    # newtons it is lighter than the water it moves, afloat with its lungs full: 16% of the bird stands out of
#                                               the water (the film: the back and the top of the head). GUESS
FEATHERS = 1.5                                # newtons of that which is the air in its feathers: what is left when it has breathed out to go under, and the
#   plumage's air has streamed off as the silver trail of bubbles every diving Humboldt leaves in the film (ZSL FVbJpQNzs6I), and what stays is
#   squeezed at depth. At 3.5 (28 Dec) a gliding bird had to hold itself down nose-first against it, and slowed at .28 m/s/s: four times a real
#   penguin's glide, so it beat its wings more than half of the time under water (owner, 28 Dec: 'trying too hard'). At 1.5, .19.
RIGHTING = .55                                # newton metres a radian of lean: that air is carried high, under the back's feathers. GUESS
LUNGS = .7                                    # and as much again and more when its lungs are full (afloat). GUESS
SKIN = .0045                                  # friction on the wetted skin: a turbulent plate's at this size and speed. GUESS
CROSS = .55                                   # cross-flow drag of the body: a plump spindle broadside (a long cylinder has 1.0). GUESS
SHED = 1.0                                    # the share of the theory's shedding along the tapering rear body (1.0 is for a thin body and no wake): what
#   carries a bird round a bend on its body. A penguin is as near the ideal spindle as any animal (drag coefficient .03 to .04 on its frontal area,
#   Bannasch 1995), and the film's birds keep their way through a bend (FVbJpQNzs6I 0:24, 0:33). At .6 (28 Dec) a bend of .3 rad/s, a circle
#   of 4 m, slowed a gliding bird twice as fast as going straight and at 1 rad/s it could not glide at all: it rowed through every bend (owner,
#   28 Dec: 'trying too hard'). At 1.0, one bird at 1.2 m/s beats 13 % of its time straight, 21 % in a bend of .7 rad/s (was 15 and 47 %), and
#   its top speed goes from 2.5 to 2.8 m/s.

SPAN = .25                                    # shoulder to wing tip: four tenths of the body's length in the film's frames
STRIPS = 4
AT = (np.arange(STRIPS) + .5) / STRIPS * SPAN + .012          # each strip's middle, out from the hinge
CHORD = np.array([.058, .067, .063, .045])    # the blade: long and narrow, widest before the middle, blunt at the tip. Area .0146 m2 a wing
HINGE = np.array([.068, .010, (.40 - PIVOT) * LEN])             # the right shoulder: four tenths of the way along, just above the middle of the flank (the film, 0:49, 0:56.9)
AXIS = .35                                    # of the chord: where the blade twists about
SLOPE = 4.2                                   # a strip's lift slope per radian (the pair's aspect ratio is about 6)
STALL = .95                                   # the most attached lift gives, as a force coefficient; less the more broadside the plate goes
PLATE = 1.15                                  # a plate broadside to the flow
LAG = .07                                     # beats by which the tip follows the root
REACH = np.radians(34)                        # how far it can bring its wings forward of their sweep: then they push ahead of its middle, and tip it
SKEW, BOTTOM = .0735, .43                     # the downstroke is the shorter half (measured: .43 of the beat)
KEEL = (np.radians(-78), np.radians(18))      # afloat: a wing hanging down as a keel (flap, sweep)
LAID = (np.radians(-12), np.radians(66))      # afloat: a wing laid back along the water line (the film, 0:49 to 0:51: one of each)
STEEP = .80                                   # radians: the steepest path down it ever wants (the film's dives are 25 to 40 degrees nose down)
HELD = (np.radians(-28), np.radians(46))      # gliding and steering: out, drooped, swept
FOLD = (np.radians(-62), np.radians(80))      # gliding straight: laid back along the flanks

HIP = np.array([.030, -.038, (.915 - PIVOT) * LEN])
LEG = .095                                    # hip to the middle of the web
WEB = .0050                                   # m2, a foot spread
FOOT_SLOPE = 2.2
PER = NS + 2 * STRIPS + 2
RHO, G, LATE = W.RHO, W.G, W.LAG            # LATE: seconds: it feels its own turning so much later


class Gains(NamedTuple):
    """What a scene's file may say about how its birds move (the row's `body`); the defaults are the motion stage's, judged beside the film."""
    neck: float = .95                         # a full curl: the neck's turn ...
    trunk: float = .75                        # ... the trunk's bend a length ...
    tail: float = .50                         # ... the tail's turn (the film, 0:57.6 to 0:58.3: one C from bill to tail)
    neck_from: float = .33                    # the neck's bend begins here (lengths from the bill) ...
    neck_over: float = .19                    # ... and is done so much nearer the bill: the head is stiff
    look: float = .55                         # radians the head leads by at a full lean
    k_pitch: float = 2.2
    k_rate: float = .45
    k_path: float = .5
    k_trim: float = .5
    steer: float = 2.2                        # radians a second a full lean is good for
    k_turn: float = .8                        # how hard it corrects a turn that is off
    work_down: float = np.radians(14.0)       # the angle the blade works at, going down
    work_up: float = np.radians(12.0)         # and going up
    k_feather: float = 8.0                    # how fast it gives
    press_most: float = .21                   # radians the working angles are shifted by, at most, to push it up or down
    ready: float = 1.0                        # the first beat waits until its lungs are this empty
    exhale: float = .5                        # seconds it takes to breathe out
    brake_flap: float = np.radians(-10)       # the inner wing in a hard turn
    brake_sweep: float = np.radians(15)
    reach_out: float = .20                    # metres out to the middle of the held wing
    lets_go: float = .35                      # m/s over which it is let go
    haste: float = 1.5                        # how much a hard turn quickens the beat, of what a start does
    pull: float = .5                          # how much harder the outer wing beats, and softer the inner, at a full lean
    row: float = .8                           # how big a stroke the outer wing rows with in a hard turn (0: as its speed asks)
    nod: float = .75                          # going down: how far the neck bends
    kick: float = 1.6                         # how hard the legs swing down to lift its rear
    quick: float = .10                        # how much a big stroke slows the beat
    first: float = .72                        # where in the beat a first stroke starts: .72 the wings rise to the top first; .5 from hanging
    stop: float = 1.03                        # it stops beating at the bottom of a stroke when it goes this much of the speed it wants ...
    go: float = .82                           # ... and beats again when it has slowed to this much of it: the glide between is what is left
    fold_after: float = .35                   # seconds of going straight until the wings lie back along the flanks
    droop: float = 0.0                        # radians by which a held blade's tip hangs below its root: it is no board
    k_afloat: float = 0.0                     # afloat: how fast it leans harder on its feet while it does not come round ...
    oar: float = 0.0                          # and how much it rows round with the outer wing
    foot: float = .7                          # ... and how much harder the outer foot then rows than the inner
    bow: float = 0.0                          # how much of a full curl a full lean bows the body by, short of turning round
    scull: float = 0.0                        # radians a hanging or laid wing moves with the paddling, afloat
    bank: float = .22                         # radians of roll, belly to the inside, a full lean asks for: it banks into a bend
    burst: float = 0.0                        # under water, the least stroke it beats with (0 cruising .. 1 a start's): a few strong strokes, then a long glide


class Pose(NamedTuple):
    """The shape a bird makes: that is all there is. Two columns: left and right."""
    phase: np.ndarray           # beats
    big: np.ndarray             # 0 the cruising stroke, 1 a start's
    curl: np.ndarray            # the whole bird curled to the right, -1..1
    arch: np.ndarray            # both ends raised
    reach: np.ndarray           # -1..1: beating, how far the stroke's path is leant, forward going down to raise the head; held, how far the wings come forward
    feather: np.ndarray         # (n, 2) the blade's turn into the downstroke and into the upstroke
    mix: np.ndarray             # (n, 2) how far each wing is in the beat
    power: np.ndarray           # (n, 2)
    twist: np.ndarray           # (n, 2) each blade's leading edge up, added to the beat's
    look: np.ndarray            # (n, 2) the head right and up
    held: np.ndarray            # (n, 2, 2) each wing's flap and sweep when it is not beating
    leg: np.ndarray             # (n, 2) each leg swung down and forward from trailing
    web: np.ndarray             # (n, 2) each foot's spread
    droop: np.ndarray           # how far a held blade's tip hangs below its root


class Feel(NamedTuple):
    """What it wants (the first seven are written from outside) and what it feels."""
    turn: np.ndarray            # radians a second, to the right
    speed: np.ndarray           # m/s
    climb: np.ndarray           # radians: the slope of its path
    afloat: np.ndarray          # bool: it means to stay at the surface
    head: np.ndarray            # afloat: its head up, or down to look under
    side: np.ndarray            # afloat: its head turned to the right (it looks about, it preens)
    keel: np.ndarray            # (n, 2, 2) how it holds each wing afloat: hanging down, or laid back
    beating: np.ndarray         # bool
    trim: np.ndarray            # afloat: what it has learnt it must lean to come round
    fresh: np.ndarray           # bool: it has felt nothing yet
    hz: np.ndarray
    straight: np.ndarray
    u: np.ndarray
    now: np.ndarray
    felt: np.ndarray
    aoa: np.ndarray
    paddle: np.ndarray
    tip: np.ndarray
    air: np.ndarray             # how full its lungs are
    pitch: np.ndarray
    path: np.ndarray
    roll: np.ndarray
    fwd: np.ndarray             # (n, 3)
    vel: np.ndarray             # (n, 3)
    rates: np.ndarray           # (n, 3) about its own axes: nose up, to the left, right side up


# ------------------------------------------------------------------------------------------------------------- the shape, compiled
_GRID = 81
_SAG = SAG(TALL)
_IX = np.clip(np.searchsorted(np.linspace(0, 1, _GRID), STA) - 1, 0, _GRID - 2)
_FX = (STA - np.linspace(0, 1, _GRID)[_IX]) * (_GRID - 1)
_I0 = int(np.clip(np.searchsorted(np.linspace(0, 1, _GRID), PIVOT) - 1, 0, _GRID - 2))
_F0 = (PIVOT - _I0 / (_GRID - 1)) * (_GRID - 1)
KEYS = ("kn", "kb", "kt", "ln", "lb", "sn", "sb", "mn", "mb")
_KN, _KB, _KT, _LN, _LB, _SN, _SB, _MN, _MB = range(9)


@fast
def _clip(v, lo, hi):
    return lo if v < lo else hi if v > hi else v


@fast
def _line(side, up, curl, arch, g, a, e, P):
    """The body's middle line on the grid, from the bill: its angle to the right `a` and up `e`, and its places `P`."""
    n = a.shape[0]
    px = py = pz = qx = qy = qz = 0.0
    for m in range(n):
        s = m / (n - 1)
        hn = _clip((g.neck_from - s) / g.neck_over, 0.0, 1.0)
        a[m] = -(side + curl * g.neck) * hn + curl * (g.trunk * (s - .5) + g.tail * _clip((s - .72) / .25, 0.0, 1.0))
        e[m] = -up * hn + arch * (s - .5)
        ce = math.cos(e[m])
        tx, ty, tz = math.sin(a[m]) * ce, math.sin(e[m]), math.cos(a[m]) * ce
        if m:
            px, py, pz = px + (tx + qx) / 2, py + (ty + qy) / 2, pz + (tz + qz) / 2
        P[m, 0], P[m, 1], P[m, 2] = px, py, pz
        qx, qy, qz = tx, ty, tz


@fast
def _stroke(ph, big, down, up, tilt):
    w = 2 * math.pi * (ph + SKEW * math.sin(math.pi * ph) ** 2)
    flap = math.radians(-3 - 17 * big) + math.radians(38 + 24 * big) * math.cos(w)
    sweep = math.radians(37) - math.radians(13) * math.cos(w + .16) - tilt * math.sin(w)
    twist = (up - down) / 2 - (up + down) / 2 * math.sin(w + .23)
    return flap, sweep, twist


@fast
def _wing(i, side, s, b):
    """One wing's flap, sweep and twist at the share `s` of its span. The beat's twist grows from nothing at the shoulder (the blade is held there)
    to its full angle at seven tenths of the span and a little more at the tip; a steering twist turns the whole blade."""
    f, w, t = _stroke(b.phase[i] - LAG * s, b.big[i], b.feather[i, 0], b.feather[i, 1], REACH * b.reach[i])
    mid, m = math.radians(-3 - 17 * b.big[i]), b.mix[i, side]
    f = mid + (f - mid) * b.power[i, side]
    return (m * f + (1 - m) * (b.held[i, side, 0] - b.droop[i] * s), m * w + (1 - m) * (b.held[i, side, 1] - REACH * abs(b.reach[i])),
            m * t * _clip(s / .7, 0.0, 1.15) + b.twist[i, side])


@fast
def _shape(dt, moved, who, b, g, R, xi, wet, base, slope, was, attack, first, pr, pt, pn, pb, mn, mb, kn, kb, kt, ln, lb, sn, sb):
    """Every swimming bird's pieces from its pose now. `was`: where its pieces were a step ago, so that plates stall by how they met the water then."""
    a, e, P = np.empty(_GRID), np.empty(_GRID), np.empty((_GRID, 3))
    d = LEN / (_GRID - 1)
    for j in range(who.shape[0]):
        i, o = who[j], j * PER
        now = moved and not first[i]
        v0 = v1 = v2 = w0 = w1 = w2 = 0.0
        if now:                                                                   # how each piece met the water in the step just gone: with the old faces
            v0 = R[j, 0, 0] * xi[j, 0] + R[j, 1, 0] * xi[j, 1] + R[j, 2, 0] * xi[j, 2]
            v1 = R[j, 0, 1] * xi[j, 0] + R[j, 1, 1] * xi[j, 1] + R[j, 2, 1] * xi[j, 2]
            v2 = R[j, 0, 2] * xi[j, 0] + R[j, 1, 2] * xi[j, 1] + R[j, 2, 2] * xi[j, 2]
            w0 = R[j, 0, 0] * xi[j, 3] + R[j, 1, 0] * xi[j, 4] + R[j, 2, 0] * xi[j, 5]
            w1 = R[j, 0, 1] * xi[j, 3] + R[j, 1, 1] * xi[j, 4] + R[j, 2, 1] * xi[j, 5]
            w2 = R[j, 0, 2] * xi[j, 3] + R[j, 1, 2] * xi[j, 4] + R[j, 2, 2] * xi[j, 5]
        _line(b.look[i, 0], b.look[i, 1], b.curl[i], b.arch[i], g, a, e, P)
        ox = P[_I0, 0] + (P[_I0 + 1, 0] - P[_I0, 0]) * _F0
        oy = P[_I0, 1] + (P[_I0 + 1, 1] - P[_I0, 1]) * _F0
        oz = P[_I0, 2] + (P[_I0 + 1, 2] - P[_I0, 2]) * _F0
        for k in range(PER):
            q = o + k
            t0, t1, t2, n0, n1, n2 = pt[q, 0], pt[q, 1], pt[q, 2], pn[q, 0], pn[q, 1], pn[q, 2]
            if k < NS:
                m, f = _IX[k], _FX[k]
                aa, ee = a[m] + (a[m + 1] - a[m]) * f, e[m] + (e[m + 1] - e[m]) * f
                sa, ca, se, ce = math.sin(aa), math.cos(aa), math.sin(ee), math.cos(ee)
                pt[q, 0], pt[q, 1], pt[q, 2] = sa * ce, se, ca * ce
                pn[q, 0], pn[q, 1], pn[q, 2] = ca, 0.0, -sa
                pb[q, 0], pb[q, 1], pb[q, 2] = -sa * se, ce, -ca * se
                pr[q, 0] = (P[m, 0] + (P[m + 1, 0] - P[m, 0]) * f - ox) * d + pb[q, 0] * _SAG[k]
                pr[q, 1] = (P[m, 1] + (P[m + 1, 1] - P[m, 1]) * f - oy) * d + pb[q, 1] * _SAG[k]
                pr[q, 2] = (P[m, 2] + (P[m + 1, 2] - P[m, 2]) * f - oz) * d + pb[q, 2] * _SAG[k]
            elif k < NS + 2 * STRIPS:
                side, z = (k - NS) // STRIPS, (k - NS) % STRIPS
                sign = 2.0 * side - 1.0
                fl, sw, tw = _wing(i, side, AT[z] / SPAN, b)
                cf, sf, cs, ss, ct, st = math.cos(fl), math.sin(fl), math.cos(sw), math.sin(sw), math.cos(tw), math.sin(tw)
                cx, cy, cz, nx, ny = -sign * ss * cf, -ss * sf, cs, -sign * sf, cf
                pb[q, 0], pb[q, 1], pb[q, 2] = sign * cs * cf, cs * sf, ss
                pt[q, 0], pt[q, 1], pt[q, 2] = ct * cx - st * nx, ct * cy - st * ny, ct * cz
                pn[q, 0], pn[q, 1], pn[q, 2] = ct * nx + st * cx, ct * ny + st * cy, st * cz
                off = (.5 - AXIS) * CHORD[z]
                pr[q, 0] = HINGE[0] * sign + pb[q, 0] * AT[z] + pt[q, 0] * off
                pr[q, 1] = HINGE[1] + pb[q, 1] * AT[z] + pt[q, 1] * off
                pr[q, 2] = HINGE[2] + pb[q, 2] * AT[z] + pt[q, 2] * off
            else:
                side = k - NS - 2 * STRIPS
                sl, cl = math.sin(b.leg[i, side]), math.cos(b.leg[i, side])
                pt[q, 0], pt[q, 1], pt[q, 2] = 0.0, -sl, cl
                pn[q, 0], pn[q, 1], pn[q, 2] = 0.0, cl, sl
                pb[q, 0], pb[q, 1], pb[q, 2] = 1.0, 0.0, 0.0
                pr[q, 0], pr[q, 1], pr[q, 2] = HIP[0] * (2.0 * side - 1.0), HIP[1] - LEG * sl, HIP[2] + LEG * cl
            web = b.web[i, k - NS - 2 * STRIPS] if k >= NS + 2 * STRIPS else 1.0
            lift = base[_LN, k] * wet[q] * web
            if now:
                x, y, z_ = was[i, k, 0], was[i, k, 1], was[i, k, 2]
                vx = v0 + w1 * z_ - w2 * y + (pr[q, 0] - x) / dt
                vy = v1 + w2 * x - w0 * z_ + (pr[q, 1] - y) / dt
                vz = v2 + w0 * y - w1 * x + (pr[q, 2] - z_) / dt
                vt, vn = vx * t0 + vy * t1 + vz * t2, vx * n0 + vy * n1 + vz * n2
                qq = max(vt * vt + vn * vn, 1e-9)
                attack[i, k] = math.atan2(vn, abs(vt))
                want, most = slope[k] * abs(vt * vn) / qq, STALL * abs(vt) / math.sqrt(qq)
                if want > most:
                    lift *= most / max(want, 1e-9)
            ln[q] = lift
            mn[q], mb[q] = base[_MN, k] * wet[q], base[_MB, k] * wet[q]                 # in the air it carries no water with it
            kn[q] = base[_KN, k] * wet[q] * web
            kb[q], kt[q], lb[q], sn[q], sb[q] = base[_KB, k] * wet[q], base[_KT, k] * wet[q], base[_LB, k] * wet[q], base[_SN, k] * wet[q], base[_SB, k] * wet[q]
            was[i, k, 0], was[i, k, 1], was[i, k, 2] = pr[q, 0], pr[q, 1], pr[q, 2]
        first[i] = False


# ------------------------------------------------------------------------------------------------------------- the reflexes, compiled

@fast
def _sense(dt, who, R, xi, m):
    k = min(dt / .25, 1.0)
    for j in range(who.shape[0]):
        i = who[j]
        fx, fy, fz = -R[j, 0, 2], -R[j, 1, 2], -R[j, 2, 2]
        if m.fresh[i]:
            m.fwd[i, 0], m.fwd[i, 1], m.fwd[i, 2] = fx, fy, fz
            m.vel[i, 0], m.vel[i, 1], m.vel[i, 2] = xi[j, 0], xi[j, 1], xi[j, 2]
        x, y, z = m.fwd[i, 0] + (fx - m.fwd[i, 0]) * k, m.fwd[i, 1] + (fy - m.fwd[i, 1]) * k, m.fwd[i, 2] + (fz - m.fwd[i, 2]) * k
        n = math.sqrt(x * x + y * y + z * z)
        m.fwd[i, 0], m.fwd[i, 1], m.fwd[i, 2] = x / n, y / n, z / n
        for c in range(3):
            m.vel[i, c] += (xi[j, c] - m.vel[i, c]) * k
        m.now[i] = xi[j, 0] * fx + xi[j, 1] * fy + xi[j, 2] * fz
        m.felt[i] = m.now[i] if m.fresh[i] else m.felt[i] + (m.now[i] - m.felt[i]) * min(dt / .12, 1.0)
        m.u[i] += (m.now[i] - m.u[i]) * min(dt / .4, 1.0)
        m.pitch[i] = math.asin(_clip(m.fwd[i, 1], -1.0, 1.0))
        m.path[i] = math.atan2(m.vel[i, 1], max(math.hypot(m.vel[i, 0], m.vel[i, 2]), .15))
        m.roll[i] = math.asin(_clip(R[j, 1, 0], -1.0, 1.0))                    # how far the right side is raised
        for c in range(3):                                                      # felt a tenth of a second late, or its reflexes chatter
            raw = R[j, 0, c] * xi[j, 3] + R[j, 1, c] * xi[j, 4] + R[j, 2, c] * xi[j, 5]
            m.rates[i, c] = raw if m.fresh[i] else m.rates[i, c] + (raw - m.rates[i, c]) * min(dt / LATE, 1.0)
        m.fresh[i] = False


@fast
def _act(dt, who, m, b, g, attack, sink, righting):
    lean2, brake = np.empty(2), np.empty(2)
    for j in range(who.shape[0]):
        i = who[j]
        fly = not m.afloat[i]
        want = max(m.speed[i], 0.0) if fly else 0.0
        short = _clip((want - m.u[i]) / max(want, .2), 0.0, 1.0)              # how far below the speed it wants
        # beats and glides
        right, turning = -m.rates[i, 1], abs(m.turn[i])
        eager = g.k_turn * (.4 + .6 * _clip((turning - 1.3) / 1.2, 0.0, 1.0))      # turning round it corrects hard; going straight a little
        lean = _clip(m.turn[i] / g.steer + eager * (m.turn[i] - right), -1.0, 1.0)
        if not fly:                                                            # afloat its feet steer it: it leans on them for as long as it does not come round
            if turning < .15 and m.speed[i] < .05:                            # it lies there: what turns it a little may
                m.trim[i] -= m.trim[i] * min(dt / .4, 1.0)
                lean = m.trim[i]
            else:
                m.trim[i] = _clip(m.trim[i] + g.k_afloat * (m.turn[i] - right) * dt, -1.0, 1.0)
                lean = _clip(m.turn[i] / g.steer + g.k_turn * (m.turn[i] - right) + m.trim[i], -1.0, 1.0)
        most = 1.0 if not fly else _clip(.42 + .58 * (turning - 1.3) / 1.2, .42, 1.0)             # a small correction is a lean of the head and one wing's harder beat; only
        lean = _clip(lean, -most, most)                                       # somebody who means to turn round curls
        hard = _clip((abs(lean) - .45) / .55, 0.0, 1.0) * (1.0 if lean > 0 else -1.0) if fly else 0.0
        free = _clip((m.felt[i] - g.reach_out * abs(right)) / g.lets_go, 0.0, 1.0)     # the inner wing is let go once the turn outruns its way: held out
        brake[0], brake[1] = _clip(-hard, 0.0, 1.0) * free, _clip(hard, 0.0, 1.0) * free      # then, it would be swept backward by the turn and stop it
        before = math.floor(b.phase[i] - BOTTOM)
        m.hz[i] += (_clip(1.49 + .36 * want + .6 * max(short, g.haste * abs(hard)), 1.4, 2.8) * (1 - g.quick * b.big[i]) - m.hz[i]) * min(dt / .3, 1.0)
        if m.beating[i]:                                                       # (the measured line, quicker when it is well short of its speed)
            b.phase[i] += m.hz[i] * dt
            if math.floor(b.phase[i] - BOTTOM) > before and ((max(m.u[i], m.felt[i]) > g.stop * want and abs(hard) < .5) or not fly):       # the end of a downstroke: by the
                #                                                                  speed it feels now, not the one it has been going at
                m.beating[i] = False
        if not m.beating[i] and fly and m.air[i] < g.ready and (m.now[i] < g.go * want or abs(hard) > .5):   # in a hard turn the outer wing rows it round
            b.phase[i] = .95 if abs(hard) > .5 else g.first                    # a turn starts on the downstroke: the film's outer wing sweeps straight down;
            m.beating[i] = True                                                # otherwise the wings rise to the top first
        beating = m.beating[i]
        b.big[i] += ((max(short, g.row * abs(hard), g.burst if fly else 0.0) if beating else 0.0) - b.big[i]) * min(dt / .25, 1.0)
        # the blade gives to the water: on each stroke its leading edge turns into the stroke until the blade meets the water at its working
        # angle (felt at seven tenths of the span, on the step just gone). Before a first beat it starts from where a cruising bird's is.
        felt = (attack[i, NS + 2] * b.mix[i, 0] + attack[i, NS + STRIPS + 2] * b.mix[i, 1]) / max(b.mix[i, 0] + b.mix[i, 1], .1)
        press = _clip(.35 * m.tip[i], -g.press_most, g.press_most)             # to go down it works the upstroke harder and the downstroke lighter
        if beating and max(b.mix[i, 0], b.mix[i, 1]) > .85:
            if b.phase[i] % 1 < BOTTOM:
                b.feather[i, 0] += g.k_feather * (-felt - (g.work_down + press)) * dt
            else:
                b.feather[i, 1] += g.k_feather * (felt - (g.work_up - press)) * dt
        b.feather[i, 0], b.feather[i, 1] = _clip(b.feather[i, 0], 0.0, math.radians(70)), _clip(b.feather[i, 1], 0.0, math.radians(55))
        # the turn
        bow = hard + g.bow * lean * (1 - abs(hard)) if fly else hard           # a bend on the way is a little of the same curl: the bent body is the rudder
        b.curl[i] += _clip(bow - b.curl[i], -5 * dt, 5 * dt)
        lean2[0], lean2[1] = lean, -lean
        for s in range(2):
            b.mix[i, s] += _clip((1.0 if beating and brake[s] < .05 else 0.0) - b.mix[i, s], -dt / .16, dt / .12)
            b.power[i, s] += (1 + g.pull * lean2[s] - b.power[i, s]) * min(dt / .2, 1.0)
        # up and down: hold the path
        err = m.climb[i] - m.path[i]
        m.aoa[i] = _clip(m.aoa[i] + g.k_trim * err * dt, -.6, .3) if fly else 0.0
        tip = m.tip[i] = g.k_pitch * (m.climb[i] + g.k_path * err + m.aoa[i] - m.pitch[i]) - g.k_rate * m.rates[i, 0]
        tilt = 1.4 * (m.roll[i] - g.bank * lean) + .35 * m.rates[i, 2]         # belly to the inside of a turn: the right side raised, turning right
        trim = _clip(.5 * tip, -.5, .5)
        b.reach[i] += _clip((_clip(.9 * tip, -1.0, 1.0) if fly else 0.0) - b.reach[i], -6 * dt, 6 * dt)   # the stroke leant over when it must tip itself
        # wings that are not beating: keels afloat; out while steering; back when it has been going straight
        m.straight[i] = m.straight[i] + dt if abs(lean) < .25 and abs(tip) < .5 and not beating else 0.0
        oar = _clip((abs(lean) - .30) / .40, 0.0, 1.0) * g.oar if not fly else 0.0      # afloat and coming round: the outer wing rows, broadside back, edge-on forward
        going = not fly and (m.speed[i] > .02 or oar > 0)
        if going:
            m.paddle[i] += 2.3 * _clip(m.speed[i] / .35, .4, 1.4) * dt
        w = 2 * math.pi * m.paddle[i]
        for s in range(2):
            twist = 0.0
            if fly:                                                            # a held blade is turned as a whole; a beating one by its working angles
                twist = _clip((trim * (1 - b.mix[i, s]) + (tilt if s == 0 else -tilt)) * (1 - brake[s]) + brake[s] * math.radians(62), -1.1, 1.1)
            rows_ = oar if (s == 0) == (lean > 0) else 0.0
            if rows_ > 0:
                twist = rows_ * math.radians(72) * _clip(.5 + 1.5 * math.cos(w), 0.0, 1.0)
            b.twist[i, s] += _clip(twist - b.twist[i, s], -8 * dt, 8 * dt)
            if not fly:
                h0, h1 = m.keel[i, s, 0], m.keel[i, s, 1]
                h0, h1 = h0 + rows_ * (math.radians(-42) - h0), h1 + rows_ * (math.radians(22) + math.radians(34) * math.sin(w) - h1)
                if g.scull and going:                                          # it does not lie like a board: the wings move a little with the paddling
                    h0 += g.scull * math.sin(.5 * w + 2.1 * s)
                    h1 += .8 * g.scull * math.sin(.5 * w + 2.1 * s - 1.2)
            elif brake[s] > .05:
                h0, h1 = g.brake_flap, g.brake_sweep
            elif m.straight[i] > g.fold_after:
                h0, h1 = FOLD[0], FOLD[1]
            else:
                h0, h1 = HELD[0], HELD[1]
            lim = (7.0 if fly or rows_ > 0 else 2.5) * dt
            b.held[i, s, 0] += _clip(h0 - b.held[i, s, 0], -lim, lim)
            b.held[i, s, 1] += _clip(h1 - b.held[i, s, 1], -lim, lim)
        b.droop[i] += ((g.droop if not fly or m.straight[i] <= g.fold_after else .4 * g.droop) - b.droop[i]) * min(dt / .3, 1.0)
        # the head, the trunk, the feet
        up = _clip((.8 if tip < 0 else .5) * tip, -g.nod, .30) if fly else m.head[i]
        aside = _clip(g.look * lean, -.55, .55) + (0.0 if fly and m.beating[i] else m.side[i])     # under water a glance only while it glides
        if not fly:
            aside = _clip(.45 * lean, -.45, .45) + m.side[i]
        fast_ = 5 * dt if fly else 2.5 * dt if m.side[i] != 0.0 else 5 * dt
        b.look[i, 0] += _clip(aside - b.look[i, 0], -fast_, fast_)
        b.look[i, 1] += _clip(up - b.look[i, 1], -5 * dt, 5 * dt)
        b.arch[i] += ((_clip(.12 * tip, -.12, .12) if fly else 0.0) - b.arch[i]) * min(dt / .3, 1.0)
        leaving = m.air[i] > .05                                               # still at the surface: the legs swing right down; under water they only trail and steer
        for s in range(2):
            sign = 1.0 if s == 0 else -1.0
            if fly:
                leg = _clip((-g.kick if tip < 0 and leaving else -.6) * tip, -.55, 1.45 if leaving else .55)
                web = _clip(.25 + .9 * abs(tip) + brake[s], .25, 1.0)
            else:
                pulls = _clip(1 + g.foot * lean2[s], 0.0, 1.8)                      # the outer foot rows harder; the inner one hangs spread, and drags
                rows = _clip(pulls, 0.0, 1.0)
                leg = .75 + (.55 * pulls * sign * math.sin(w) if going else 0.0) + .35 * (1 - rows)
                web = .6 + .4 * (rows * math.tanh(-4 * sign * math.cos(w)) + 1 - rows) if going else .5      # spread while that leg is going back
            b.leg[i, s] += _clip(leg - b.leg[i, s], -9 * dt, 9 * dt)
            b.web[i, s] += _clip(web - b.web[i, s], -12 * dt, 12 * dt)
        m.air[i] += _clip((0.0 if fly else 1.0) - m.air[i], -dt / g.exhale, dt / .8)     # it breathes out to go under, and in again at the top
        righting[j] = RIGHTING + LUNGS * m.air[i]                              # full lungs lie along its back and hold it upright
        sink[j] = -(FEATHERS + (BUOY - FEATHERS) * m.air[i])


# ------------------------------------------------------------------------------------------------------------- the two, for a world

def _constants() -> tuple[dict, np.ndarray]:
    """One bird's pieces: every field of swim.Pieces that does not change with its shape, and each plate's lift slope."""
    k = {f: np.zeros(PER) for f in W.Pieces.FIELDS}
    h, w, ds = TALL * LEN, WIDE * LEN, DS * LEN
    s = slice(0, NS)
    vol = FULL * np.pi / 4 * h * w * ds
    k["mu"][s] = RHO * vol
    k["mn"][s] = RHO * np.pi / 4 * h ** 2 * ds
    k["mb"][s] = RHO * np.pi / 4 * w ** 2 * ds
    k["kn"][s] = .5 * RHO * CROSS * h * ds
    k["kb"][s] = .5 * RHO * CROSS * w * ds
    k["kt"][s] = .5 * RHO * SKIN * np.pi * np.sqrt((h ** 2 + w ** 2) / 2) * ds
    lost = lambda m: np.concatenate([np.maximum(m[:-1] - m[1:], 0), m[-1:]])      # noqa: E731
    k["sn"][s] = SHED * lost(RHO * np.pi / 4 * h ** 2)
    k["sb"][s] = SHED * lost(RHO * np.pi / 4 * w ** 2)
    k["iroll"][s] = RHO * vol * (h ** 2 + w ** 2) / 16
    k["kroll"][s] = .5 * RHO * CROSS * np.maximum(h, w) ** 4 / 32 * ds * .3
    slope = np.zeros(PER)
    head = STA < .21                                                       # the head and bill: a small rudder and elevator with a long arm
    k["ln"][s] += head * .5 * RHO * 1.5 * h * ds
    k["lb"][s] += head * .5 * RHO * 1.5 * w * ds
    dr = SPAN / STRIPS
    for side in (0, 1):
        f = slice(NS + side * STRIPS, NS + (side + 1) * STRIPS)
        k["mu"][f] = RHO * .8 * CHORD * .011 * dr
        k["mn"][f] = RHO * np.pi / 4 * CHORD ** 2 * dr
        k["kn"][f] = .5 * RHO * PLATE * CHORD * dr
        k["kt"][f] = .5 * RHO * .02 * 2 * CHORD * dr
        k["ln"][f] = .5 * RHO * SLOPE * CHORD * dr
        slope[f] = SLOPE
    g = NS + 2 * STRIPS
    k["mu"][g:] = RHO * WEB * .006
    k["mn"][g:] = RHO * np.pi / 4 * .06 ** 2 * .06
    k["kn"][g:] = .5 * RHO * PLATE * WEB
    k["kt"][g:] = .5 * RHO * .02 * 2 * WEB
    k["ln"][g:] = .5 * RHO * FOOT_SLOPE * WEB
    slope[g:] = FOOT_SLOPE
    return k, slope


ONE, SLOPES = _constants()
BASE = np.ascontiguousarray(np.stack([ONE[f] for f in KEYS]))
MASS = float(ONE["mu"].sum())
HALF = np.concatenate([WIDE * LEN / 2, np.full(2 * STRIPS + 2, .012)])         # each piece's half thickness sideways, for what it meets
HIGH = np.concatenate([TALL * LEN / 2, np.full(2 * STRIPS + 2, .012)])         # and its half height


def pieces(m: int) -> W.Pieces:
    """Swim pieces for m birds."""
    p = W.Pieces(np.repeat(np.arange(m), PER))
    for f in W.Pieces.FIELDS:
        setattr(p, f, np.tile(ONE[f], m))
    return p


class Birds:
    """`n` penguins and the shape each makes. `POSE`: the names; each is an array of n."""

    POSE = Pose._fields

    def __init__(self, n=1, gains: Gains | None = None):
        self.n, self.g = n, Gains(*(float(v) for v in (gains or Gains())))
        two = lambda a, b=None: np.tile([a, a if b is None else b], (n, 1)).astype(float)      # noqa: E731
        self.at = Pose(np.full(n, .5), np.zeros(n), np.zeros(n), np.zeros(n), np.zeros(n), two(np.radians(31.0), np.radians(11.0)), two(0.0), two(1.0), two(0.0), two(0.0),
                       np.tile(np.array(KEEL), (n, 2, 1)), two(0.0), two(.6), np.zeros(n))
        self.was, self.attack, self.first = np.zeros((n, PER, 3)), np.zeros((n, PER)), np.ones(n, bool)

    def __getattr__(self, name):                      # b.phase, b.curl ...: the arrays themselves
        if name in Pose._fields and "at" in self.__dict__:
            return getattr(self.__dict__["at"], name)
        raise AttributeError(name)

    def rest(self, i, held=KEEL) -> None:
        """Bird i begins anew: straight, its wings held so."""
        a = self.at
        a.phase[i], a.feather[i], a.power[i], a.held[i], a.web[i] = .5, (np.radians(31.0), np.radians(11.0)), 1.0, held, .6
        for q in (a.big, a.curl, a.arch, a.reach, a.mix, a.twist, a.look, a.leg, a.droop, self.attack):
            q[i] = 0.0
        self.first[i] = True

    def pose(self) -> dict:
        return {k: getattr(self.at, k).copy() for k in self.POSE}

    def shape(self, p: W.Pieces, who, swim: W.Swim | None = None, dt=0.0, wet=None):
        """Write this step's pieces for the birds `who`. With `swim`: the plates stall by how they met the water in the step just gone; `wet`: how much
        of each piece is under water (what is in the air neither lifts nor drags)."""
        wet = np.ones(len(who) * PER) if wet is None else wet
        R, xi = (np.zeros((0, 3, 3)), np.zeros((0, 6))) if swim is None else (swim.R, swim.xi)
        _shape(float(dt), swim is not None, who, self.at, self.g, R, xi, wet, BASE, SLOPES, self.was, self.attack, self.first, p.r, p.t, p.n, p.b,
               p.mn, p.mb, p.kn, p.kb, p.kt, p.ln, p.lb, p.sn, p.sb)


class Reflex:
    """What a penguin does with its body to get what it wants. In: `turn` (radians a second, positive to the right), `speed` (m/s), `climb`
    (radians: the slope of its path) and `afloat` (it means to stay at the surface); `head`, `side` (afloat: its head up or down, and aside).
    Each step: `sense(swim, who, dt)`, `act(swim, who, dt)`, then `Birds.shape`.

    - speed, under water: it beats, a whole beat at a time, faster and with a bigger stroke the further it is below the speed it wants, and when
      it is going fast enough it stops at the bottom of a stroke. Wings that are not beating are held out and drooped while it is steering,
      and laid back along the flanks when it has been going straight for a moment.
    - up and down: the head goes first (the neck raised or lowered), the feet behind it are the elevator, and both blades' leading edges turn
      with it. Beating, it leans the stroke's path: to put its head down the blades go down further back, behind its middle, and come up
      further forward, so every stroke lifts its tail. Gliding, it brings its held wings forward so that their push comes ahead of its middle.
      It holds its PATH: being light, it finds the nose-down angle that keeps it from floating up.
    - turning: the head turns into the turn; beating, the outer wing beats harder; a hard turn is a curl of the whole body with the inner wing
      stopped and thrown out flat against the water as a brake, while the outer wing rows on (the film at 8 frames a second, 0:57.4 to 0:58.9).
    - its back up: one blade's leading edge up and the other's down.
    - the air it holds: afloat its lungs are full; to go under it breathes out, and is then lighter than the water only by its feathers' air.
    - afloat: wings hung down as keels or laid back, the feet paddling in turn, each web spread on the way back and closed on the way forward; it
      turns by paddling harder on one side.
    """

    def __init__(self, body: Birds):
        self.b, n = body, body.n
        z = lambda: np.zeros(n)                        # noqa: E731
        self.at = Feel(z(), z(), z(), np.ones(n, bool), np.full(n, -.05), z(), np.tile(np.array(KEEL), (n, 2, 1)), np.zeros(n, bool), z(), np.ones(n, bool), np.full(n, 2.0),
                       z(), z(), z(), z(), z(), z(), z(), np.ones(n), z(), z(), z(), np.zeros((n, 3)), np.zeros((n, 3)), np.zeros((n, 3)))

    def rest(self, i) -> None:
        """Bird i has felt nothing yet."""
        a = self.at
        for q in (a.trim, a.turn, a.speed, a.climb, a.side, a.straight, a.u, a.now, a.felt, a.aoa, a.paddle, a.tip, a.pitch, a.path, a.roll, a.fwd, a.vel, a.rates):
            q[i] = 0.0
        a.head[i], a.hz[i], a.air[i], a.beating[i], a.fresh[i], a.afloat[i] = -.05, 2.0, 1.0, False, True, True

    def __getattr__(self, name):
        if name in Feel._fields and "at" in self.__dict__:
            return getattr(self.__dict__["at"], name)
        raise AttributeError(name)

    def sense(self, swim, who, dt):
        _sense(float(dt), who, swim.R, swim.xi, self.at)

    def act(self, swim, who, dt):
        _act(float(dt), who, self.at, self.b.at, self.b.g, self.b.attack, swim.sink, swim.righting)


# ------------------------------------------------------------------------------------------------------------- what is sent, and back

EXTRA = 15
# The record's usual fields: bend = curl (-1..1); phase the beat; amp how far the wings are in the beat; pect the paddling feet's turn; pamp the air in its
# lungs; k = head to the right / LOOK, head up / LOOK, arch / ARCH. Beyond it, x[...], each wing by its angle and not by the stroke's phase, because the
# two differ in every turn and lie still in a glide:
#   left wing 0..4, right wing 5..9:   flap at the shoulder / FLAP, flap at the tip / FLAP, sweep / SWEEP, twist at the shoulder / TWIST, twist at .7 of the span / TWIST
#   10, 11: left and right leg swung down from trailing / LEG;  12, 13: left and right web's spread 0..1;  14: air in its coat 0..1
LOOK, ARCH, FLAP, SWEEP, TWIST_, LEG_ = 1.6, .2, 2.0, 1.6, 1.4, 1.6


@fast
def _record(b, coat, k, x):
    for i in range(b.phase.shape[0]):
        k[i, 0], k[i, 1], k[i, 2] = b.look[i, 0] / LOOK, b.look[i, 1] / LOOK, b.arch[i] / ARCH
        for s in range(2):
            f0, _, t0 = _wing(i, s, 0.0, b)
            f1, _, _ = _wing(i, s, 1.0, b)
            _, w, _ = _wing(i, s, .5, b)
            _, _, t7 = _wing(i, s, .7, b)
            x[i, 5 * s], x[i, 5 * s + 1], x[i, 5 * s + 2], x[i, 5 * s + 3], x[i, 5 * s + 4] = f0 / FLAP, f1 / FLAP, w / SWEEP, t0 / TWIST_, t7 / TWIST_
            x[i, 10 + s], x[i, 12 + s] = b.leg[i, s] / LEG_, b.web[i, s]
        x[i, 14] = coat[i]


def to_record(birds: Birds, coat) -> tuple[np.ndarray, np.ndarray]:
    """(k (n, 3), x (n, EXTRA)) for base.write_bodies."""
    k, x = np.empty((birds.n, 3)), np.empty((birds.n, EXTRA))
    _record(birds.at, np.ascontiguousarray(coat, float), k, x)
    return k, x


def from_record(bend, k, x) -> dict:
    """One bird's shape from its record's numbers (-1..1): `side`, `up`, `curl`, `arch`; `flap` (2, 2: left and right; shoulder and tip), `sweep` (2,),
    `twist` (2, 2: shoulder and .7 of the span), `leg`, `web` (2,), `coat`."""
    w = np.asarray(x[:10], float).reshape(2, 5)
    return {"side": k[0] * LOOK, "up": k[1] * LOOK, "curl": float(bend), "arch": k[2] * ARCH, "flap": w[:, :2] * FLAP, "sweep": w[:, 2] * SWEEP, "twist": w[:, 3:] * TWIST_,
            "leg": np.asarray(x[10:12], float) * LEG_, "web": np.asarray(x[12:14], float), "coat": float(x[14])}


def middle(s, side, up, curl, arch, g: Gains = Gains()):
    """The body's middle line at `s` (m,) of one bird: (place (m, 3) from its frame's origin, metres; toward the tail, to the right, up). For drawing: the
    physics' own is _line."""
    a, e, P, t = np.empty(_GRID), np.empty(_GRID), np.empty((_GRID, 3)), np.linspace(0, 1, _GRID)
    _line(float(side), float(up), float(curl), float(arch), g, a, e, P)
    at = lambda q, s: np.stack([np.interp(s, t, q[:, c]) for c in range(3)], 1)      # noqa: E731
    s = np.atleast_1d(np.asarray(s, float))
    X = (at(P, s) - at(P, np.array([PIVOT]))) * LEN / (_GRID - 1)
    a, e = np.interp(s, t, a), np.interp(s, t, e)
    return (X, np.stack([np.sin(a) * np.cos(e), np.sin(e), np.cos(a) * np.cos(e)], -1), np.stack([np.cos(a), 0 * a, -np.sin(a)], -1),
            np.stack([-np.sin(a) * np.sin(e), np.cos(e), -np.cos(a) * np.sin(e)], -1))


def blade(sign, flap, sweep, twist):
    """A wing's axes for those angles (any shape): out along the span, from the leading edge to the trailing, and the face's normal (up at rest)."""
    cf, sf, cs, ss = np.cos(flap), np.sin(flap), np.cos(sweep), np.sin(sweep)
    span = np.stack([sign * cs * cf, cs * sf, ss], -1)
    chord = np.stack([-sign * ss * cf, -ss * sf, cs], -1)
    nor = np.stack([-sign * sf, cf, 0 * cf], -1)
    ct, st = np.cos(twist)[..., None], np.sin(twist)[..., None]
    return span, ct * chord - st * nor, ct * nor + st * chord
