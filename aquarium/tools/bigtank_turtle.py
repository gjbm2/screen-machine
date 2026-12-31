"""The big tank's green turtle: its shape from curves, and its stroke as a closed form that a vertex shader can repeat.

Lengths are in shell lengths (SL, straight); nose -Z, back +Y, right side +X, the origin in the middle of the shell. A rest point has a fourth number,
its part: 0 shell, 1 front flipper (x = side * distance along it, z = across it), 2 hind flipper (x = side * (.5 + across), z = along), 3 head and neck.

The front flipper's path is measured: the swimming curves of a wild green turtle (van der Geest et al. 2022) as printed in github.com/zpatty/drl-turtle,
save_green_sea_turtle_swimming_coefficients.m. Here: the direction from elbow to tip, and the elbow, refitted with 4 and 2 harmonics (1.5 degrees off on
average, 3.7 at worst), and the twist (72 degrees nose down going down, 28 nose up coming back). A beat is 4.2 s: down in 0-.31 of it, the rest is
the slow way back. Sizes against the shell, the glide, the resting pose, the hind flippers and the neck are by eye from photographs: GUESS.
"""
from __future__ import annotations

import numpy as np
from scipy.interpolate import PchipInterpolator as Curve

BEAT = 4.2                                    # seconds
GLIDE_AT = .66                                # of the beat: where a glide begins and ends, the flipper level on its way back
HALF, LENGTH = .75, 1.1                       # of the maps
HEAD_MAP = 2.6                                # the head is drawn this much larger on its map

# rows: 1, cos, sin, cos 2, sin 2 ... of the beat; columns: outwards, up, aft
DIR = np.array([[.589, -.05, .207], [.095, .62, -.582], [-.23, -.392, .148], [-.108, .244, -.031], [.238, -.198, -.163], [-.125, .082, .057],
                [.068, .14, -.015], [-.046, -.036, -.016], [-.031, .061, .003]])
ELBOW = np.array([[0, 0, 0], [-.057, .1, -.018], [.023, -.147, -.008], [-.003, .033, -.013], [.032, -.017, -.016]])     # in forearm lengths, about its mean

FRONT = 0.45                                  # from the origin to the shell's front edge
# a front flipper under the shell (clear()): it may rise no more than CLEAR[2] a metre out from the shoulder, and bends up to its own line from
# CLEAR[0] to CLEAR[1] m out, past the shell's edge. Without it the flipper came up through the carapace's front edge at the top of the beat,
# 14 cm (owner, 26 Dec: "fins ... go through its shell when fully lifted"). Its tip, and so its thrust, are as before
CLEAR = .20, .32, -.10
SHOULDER = np.array([.150, -.018, -.315])
UPPER = np.array([.175, .0, -.055])           # shoulder to elbow, on average
ARM, FORE = float(np.linalg.norm(UPPER)), .53
REACH = ARM + FORE
HIP, HIND = np.array([.125, -.035, .375]), .31
SNOUT = -(FRONT + .27)

WIDE = Curve([0, .012, .04, .10, .20, .33, .47, .62, .76, .87, .94, .985, 1.0], [.085, .135, .205, .295, .372, .412, .406, .366, .288, .196, .120, .052, .016])
DOME = Curve([0, .10, .25, .42, .60, .80, .93, 1.0], [.034, .118, .196, .224, .196, .110, .044, .012])
# the belly under the shell's edge. Measured from the side (24 Dec; iNaturalist photographs of whole animals side on): about a third of the shell's
# height above it, .07 of its length; at .096 it hung like a boat's hull
KEEL = Curve([0, .07, .17, .31, .47, .64, .80, .92, 1.0], [.012, .034, .059, .072, .069, .053, .030, .013, .005])      # (a bowl, deepest under the shoulders and running up to the tail: a level one was a box from the side)
RIM = Curve([0, .15, .45, .8, 1.0], [.020, -.012, -.030, -.022, -.004])           # height of the shell's edge



def ACROSS(q):
    """Where a point at q (0 the middle .. 1 the edge) of the shell's upper side lies on its map, by the length of the curve at its widest: seen
    from straight above the steep sides had next to no map, and what was painted there came out stretched."""
    t = np.linspace(0, 1, 2001)
    y = DOME(.42) * (.90 * (1 - t ** 2.2) ** .92 + .10 * np.maximum(1 - t * 1.6, 0)) + .012 * ramp(1, .9, t)
    run = np.concatenate([[0], np.cumsum(np.hypot(np.diff(y), WIDE(.42) * np.diff(t)))])
    return np.interp(q, t, run / run[-1])


LEAD = Curve([0, .15, .26, .36, .44, .52, .62, .70, REACH], [-.058, -.062, -.078, -.092, -.088, -.064, -.012, .046, .092])
TRAIL = Curve([0, .15, .26, .36, .46, .56, .64, .69, REACH], [.062, .066, .072, .070, .066, .070, .088, .101, .104])
# The hind edge is scalloped: each plate of its row stands out as a lobe, deep near the arm, gone towards the tip. The drawn edge is TRAIL + HEM; TRAIL
# itself, which the swimming reckons with, runs through the middle of the lobes.
LOBES = np.array([.215, .268, .322, .374, .424, .472, .517, .560, .601, .640])      # where one lobe ends and the next begins


def HEM(r):
    r = np.asarray(r, float)
    k = np.clip(np.searchsorted(LOBES, r) - 1, 0, len(LOBES) - 2)
    u = np.clip((r - LOBES[k]) / (LOBES[k + 1] - LOBES[k]), 0, 1)
    lobe = np.sqrt(np.maximum(1 - np.abs(2 * u ** 1.25 - 1) ** 2.4, 0)) - .83          # fullest towards the tip side, a notch between two
    return .0105 * lobe * ramp(.205, .25, r) * (1 - .72 * ramp(.36, .62, r)) * ramp(.645, .62, r)


THICK = Curve([0, .14, .24, .36, .50, .65, REACH], [.030, .040, .036, .024, .015, .008, .002])

# the head and neck along h, from the snout: half width, up, down, height of the middle
HW = Curve([0, .0015, .006, .02, .045, .08, .12, .155, .19, .225, .28, .36, .50], [.0002, .016, .030, .044, .057, .070, .079, .081, .074, .071, .086, .114, .135])
HU = Curve([0, .0015, .006, .02, .045, .08, .12, .155, .19, .225, .28, .36, .50], [.0002, .013, .026, .042, .059, .070, .072, .069, .061, .057, .062, .070, .07])
HD = Curve([0, .0015, .006, .02, .045, .08, .12, .155, .19, .225, .28, .36, .50], [.0002, .016, .031, .043, .050, .056, .062, .064, .061, .060, .064, .055, .03])
HY = Curve([0, .05, .12, .20, .30, .50], [.012, .018, .020, .012, .0, .010])
EYE = (.066, np.radians(63))                  # along h, and round from the top


def ramp(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


# ------------------------------------------------------------------------------------------------------------ stroke

# The front flipper's twist through a beat: degrees nose down in the down stroke, how far it turns back for the up stroke, when it turns back
# (from, to) and when it turns over again (from, to; turns, may run past 1). Found by free swimming (bigtank_turtle_swim): those that carry the
# turtle far on a beat with its shell level, and whose down stroke is the strong one, so that a stronger outer stroke leans it into its turn. The film's own angles cannot be read; the move shader holds the same numbers.
# The first set is what the turtle that is carried along (bigtank_turtle_behave) shows, the second (`own`) the one that swims by its flippers.
TWIST = (72.0, 100.0, .20, .417, .86, 1.0), (44.0, 66.0, .12, .34, .90, 1.02)


def twist(turns, own=False):
    top, far, a, b, c, d = TWIST[bool(own)]
    p = np.asarray(turns, float) % 1
    p = p + (p < d - 1)
    return np.radians(top - far * (ramp(a, b, p) - ramp(c, d, p)))


def beat(turns, own=False):
    """The measured pose at a moment of the beat (turns; any shape): flipper direction, elbow, twist (radians, nose down)."""
    a = 2 * np.pi * np.asarray(turns, float)[..., None]
    rows = np.concatenate([np.ones_like(a)] + [f(k * a) for k in range(1, 5) for f in (np.cos, np.sin)], -1)
    return rows @ DIR, UPPER + FORE * (rows[..., :5] @ ELBOW), twist(turns, own)


GLIDING = np.array([.84, -.20, .50]), UPPER, np.radians(4)
FOLDED = np.array([.40, -.20, .89]), UPPER + [-.01, -.02, .02], np.radians(12)      # along the shell: at rest, or passing close to the glass


def clear(r, y):
    """How far a front flipper's line at r from the shoulder, y high, is pressed down (CLEAR): under the shell it may rise no more than CLEAR[2]
    a metre out; from CLEAR[0] to CLEAR[1] it bends up to its own line, which beyond is untouched (the stroke's reach and thrust stay as measured)."""
    return np.maximum(y - SHOULDER[1] - CLEAR[2] * r, 0) * (1 - ramp(CLEAR[0], CLEAR[1], r))


def _mix(a, b, t):
    return [x + (y - x) * t for x, y in zip(a, b)]


R = np.linspace(0, REACH, 33)


def _flipper(phase, amp, fold, trim=0.0, own=False, pressed=True):
    """The flipper's line and frame at each R: place, across (towards the hind edge), out of its upper face; for the right side.
    `trim`: its leading edge turned up by this much (radians): how it steers up and down, and rolls. Turned down, it is left alone through
    the down stroke of a beat: there the flipper already meets the water edge on, and turning it further only brakes (free-swimming check)."""
    late = .045 * np.clip((R - ARM) / FORE, 0, 1) ** 1.5            # the outer flipper follows a little behind: it bends (GUESS)
    d, e, tw = beat(phase - late, own)
    a = amp
    back = (np.radians(TWIST[bool(own)][0]) - tw) / np.radians(TWIST[bool(own)][1])                  # 0 through the down stroke, 1 on the way back up
    d, e, tw = (g + (b - g) * a for g, b in zip(_mix(GLIDING, FOLDED, fold), (d, e, tw)))
    tw = tw - trim * (1.0 if trim >= 0 else 1 - a * (1 - back))
    d = d / np.linalg.norm(d, axis=-1, keepdims=True)
    u = np.broadcast_to(e if np.ndim(e) == 1 else e[:1], (len(R), 3)) / ARM
    b = ramp(.06, .36, R)[:, None]
    D = u * (1 - b) + d * b
    D = D / np.linalg.norm(D, axis=1, keepdims=True)
    step = (D[1:] + D[:-1]) / 2 * R[1]
    line = np.concatenate([np.zeros((1, 3)), np.cumsum(step, 0)]) + SHOULDER
    if pressed:                                                     # (stroke() presses each point at its own r, as the shader does)
        line[:, 1] -= clear(R, line[:, 1])
    h = np.maximum(np.hypot(D[:, 0], D[:, 1]), 1e-3)
    co, si = D[:, 0] / h, D[:, 1] / h
    C, N = np.stack([-D[:, 2] * co, -D[:, 2] * si, h], 1), np.stack([-si, co, 0 * h], 1)
    t = (tw * ramp(.05, .34, R))[:, None]
    return line, C * np.cos(t) + N * np.sin(t), N * np.cos(t) - C * np.sin(t)


def trim_of(look, fold):
    """Each front flipper's leading edge turned up (radians; left, right), from where the head looks: see TRIM. None when it lies folded on the sand."""
    free = 1 - min(fold) ** 1.5
    up, aside = TRIM[1] * look[1] * free, TRIM[0] * look[0] * free
    return up + aside, up - aside


def stroke(P, phase, left=1.0, right=1.0, fold=(0.0, 0.0), look=(0.0, 0.0), rudder=0.0, lift=0.0, spread=.42, trim=(0.0, 0.0), own=False):
    """Rest points (n x 4) -> points now (n x 3). `left`, `right`: 0 gliding .. 1 the full beat; `fold`: each side's flipper laid back along the shell;
    `look`: the head to the right and up (radians); `rudder`: the hind flippers to the right; `lift`: up; `trim`: each front flipper's leading
    edge turned up (radians): for a turtle that swims by its own flippers, trim_of(look, fold); `own`: it is one (TWIST, FEET)."""
    part, out = P[:, 3], P[:, :3].copy()
    for side, amp, f, tr in ((-1, left, fold[0], trim[0]), (1, right, fold[1], trim[1])):
        m = (part == 1) & (P[:, 0] * side >= 0)
        if m.any():
            r, frame = np.abs(P[m, 0]), _flipper(phase, amp, f, tr, own, pressed=False)
            line, C, N = (np.stack([np.interp(r, R, q[:, k]) for k in range(3)], 1) for q in frame)
            line[:, 1] -= clear(r, line[:, 1])
            q = line + C * P[m, 2:3] + N * P[m, 1:2]
            out[m] = q * [side, 1, 1]
        m = (part == 2) & (P[:, 0] * side >= 0)
        if m.any():
            c, l = np.abs(P[m, 0]) - .5, P[m, 2]
            a = side * (spread + .05 * np.sin(2 * np.pi * phase) * amp) + rudder
            up = lift + .10 * np.cos(2 * np.pi * phase) * amp
            tilt = FEET[2] * ramp(0, .10, l) * max(1 - 2.2 * min(fold) ** 1.5, 0) * own          # flat on the sand
            c, y = c * np.cos(tilt) + P[m, 1] * np.sin(tilt), P[m, 1] * np.cos(tilt) - c * np.sin(tilt) + up * l * l / HIND * .8 - .02 * l / HIND
            out[m] = np.stack([side * HIP[0] + np.sin(a) * l + side * c * np.cos(a), HIP[1] + y, HIP[2] + np.cos(a) * l - side * c * np.sin(a)], 1)
    m = part == 3
    if m.any():                                                     # the neck bends as an arc, the head beyond it stays straight
        base, bend = -FRONT + .10, .20
        d = np.maximum(base - P[m, 2], 0)
        k = max(float(np.hypot(*look)), 1e-6)
        ux, uy = look[0] / k, look[1] / k
        q = np.minimum(d / bend, 1)
        th, rad, far = k * q, bend / k, np.maximum(d - bend, 0)
        fwd, off = rad * np.sin(th) + far * np.cos(th), rad * (1 - np.cos(th)) + far * np.sin(th)
        s = P[m, 0] * ux + (P[m, 1]) * uy                             # how far a point is to the side the neck bends to
        x, y = P[m, 0] + ux * (off + s * (np.cos(th) - 1)), P[m, 1] + uy * (off + s * (np.cos(th) - 1))
        z = np.where(d > 0, base - fwd + s * np.sin(th), P[m, 2])
        out[m] = np.stack([x, y, z], 1)
    return out


# ------------------------------------------------------------------------------------------------------------ the wire

LOOK, RUDDER = (.55, .5), .75                 # what a k of 1 stands for: the head's look to the right and up, the hind flippers' rudder (radians)
TRIM = (.70, .70)                             # a turtle on its own flippers (record's `own`): they follow the head. Their leading edges turn apart by this much of its look aside (it
                                              # rolls into the turn it looks into), and up by this much of its look up (it climbs where it looks).
                                              # It swims by its own flippers (bigtank_turtle_swim.py): without this it can neither bank nor climb

FEET = .08, .72, np.radians(40)               # a turtle on its own flippers trails its hind feet (spread from the middle line swimming, and lying flat) with their outer edges turned
                                              # down by this much, soles inwards: a fin that holds it straight, and the rudder it steers a glide by (the angle: GUESS)


def record(phase, effort, held, fold, look=(0.0, 0.0), rudder=0.0, own=False) -> dict:
    """The pose as the wire record carries it (docs/AQUARIUM.md section 3; aquarium/handover/big-tank-turtle.md has the table). `effort`, `fold`:
    left and right. phase: the beat, turns. amp: the stronger front flipper's share of the beat, 0 gliding .. 1. bend: (right - left) / the stronger
    one. pamp: the more folded flipper's fold. pect: 0.5 + 0.25 x (right fold - left fold) / the larger; it stays between 0.25 and 0.75, so that
    the plug-in, which reads it as an angle, never takes it the short way round. k: three slow values, each -1 .. 1, for when the record has them.
    `own`: a turtle that swims by its own flippers (bigtank_turtle_swim.py), whose front flippers follow its head (TRIM). It says so in pect, in
    the half of the circle the other never uses: 0 + 0.125 x the same balance, so between 0.875 and 0.125 through 0."""
    top, most = float(max(effort)), float(max(fold))
    bal = float(fold[1] - fold[0]) / most if most > .02 else 0.0
    return {"phase": float(phase), "amp": top * (1 - float(held)), "bend": float(effort[1] - effort[0]) / max(top, 1e-4), "pamp": most,
            "pect": (1 + .125 * bal) % 1.0 if own else .5 + .25 * bal,
            "k": (float(look[0]) / LOOK[0], float(look[1]) / LOOK[1], float(rudder) / RUDDER)}


def posed(rec, has_k=True) -> dict:
    """The record read back as bigtank_turtle_move.hlsl reads it: stroke()'s arguments. What the record does not carry is made up here as there:
    lying flat from both flippers being folded, the hind flippers' lift from the head's look up, and with no k the rudder from the bend."""
    amp, bend, most = rec["amp"], rec["bend"], rec["pamp"]
    own = abs(rec["pect"] % 1.0 - .5) > .3125                    # it swims by its own flippers (record): they follow its head
    bal = float(np.clip(((rec["pect"] + .5) % 1.0 - .5) * 8 if own else (rec["pect"] - .5) * 4, -1, 1))
    fold = most * (1 - max(bal, 0)), most * (1 + min(bal, 0))
    flat = min(fold) ** 1.5
    k = rec.get("k", (0, 0, 0)) if has_k else (0, 0, 0)
    look = k[0] * LOOK[0], k[1] * LOOK[1]
    rudder = k[2] * RUDDER if has_k else float(np.clip(1.974 * bend * (1 - most) ** 2, -RUDDER, RUDDER)) * (1 - flat)
    return {"left": amp * (1 - max(bend, 0)), "right": amp * (1 + min(bend, 0)), "fold": fold, "look": look, "rudder": rudder,
            "lift": .45 * look[1] * (1 - flat) - .06 * flat, "spread": FEET[0] + (FEET[1] - FEET[0]) * flat if own else .42 + .30 * flat,
            "trim": trim_of(look, fold) if own else (0.0, 0.0), "own": own}


# ------------------------------------------------------------------------------------------------------------- shape

def _grid(nu, nv):
    i = np.arange((nu - 1) * nv).reshape(nu - 1, nv)[:, :-1].ravel()
    return np.concatenate([np.stack([i, i + nv, i + 1], 1), np.stack([i + 1, i + nv, i + nv + 1], 1)])


def skull(h, a):
    """The head's surface: h from the snout, a round from the top (radians, positive to the right)."""
    h, a = np.broadcast_arrays(h, a)
    c, s = np.cos(a), np.sin(a)
    up = np.where(c > 0, HU(h), HD(h))
    cheek = 1 + .06 * np.exp(-((np.abs(a) - 1.9) / .5) ** 2 - ((h - .14) / .05) ** 2)
    brow = .0045 * np.exp(-((np.abs(a) - .72) / .22) ** 2 - ((h - .060) / .022) ** 2)
    beak = -.0030 * np.exp(-((np.abs(a) - 1.85) / .10) ** 2) * ramp(.115, .09, h)      # the gape
    k = 1 + (brow + beak) / .05
    # the neck's loose skin lies in thick folds, crowding towards the shell's opening; the head is drawn .15 longer than its map, forwards from
    # its joint with the neck (measured: snout to nape .23 of the shell's length, .14 high; it was .20 and .12)
    # (slanting and uneven: even rings read as a stack of discs)
    fold = 1 + (.014 * np.sin(2 * np.pi * (h / .041 + .8 * np.sin(1.0 * a + 1) + .30 * np.sin(3 * a + 21 * h))) + .012 * np.sin(2 * np.pi * (h / .067 - .6 * np.cos(2 * a + .7)))) * ramp(.225, .285, h) * ramp(.44, .38, h)
    z = SNOUT + h - .15 * np.maximum(.21 - h, 0)
    return np.stack([HW(h) * np.sign(s) * np.abs(s) ** .92 * cheek * k * fold, HY(h) + up * np.sign(c) * np.abs(c) ** .92 * k * fold, z], -1)


def shape(fine=1.0):
    """{points (n x 4), faces, colours, flat, skin: 0 shell above, 1 below, 2 flippers, 3 head above, 4 head's sides, -1 plain}"""
    parts = []

    def add(p, part, colour=None, flat=None, skin=-1):
        n, m = p.shape[:2]
        q = np.concatenate([p, np.full((n, m, 1), float(part))], -1).reshape(-1, 4)
        parts.append((q, _grid(n, m), np.zeros((n * m, 3)) if colour is None else np.broadcast_to(colour, (n, m, 3)).reshape(-1, 3),
                      np.zeros((n * m, 2)) if flat is None else np.stack(np.broadcast_arrays(*flat), -1).reshape(-1, 2), np.full(n * m, skin)))

    # the shell
    n, m = int(170 * fine), int(150 * fine)
    v = ((1 - np.cos(np.linspace(0, np.pi, n))) / 2)[:, None]
    s = np.sin(np.linspace(-1, 1, m) * np.pi / 2)[None]
    x = WIDE(v) * s * (1 + (.004 + .020 * ramp(.50, .9, v)) * np.abs(np.sin(np.pi * 11 * v)) * np.abs(s) ** 8)
    q = np.abs(s)
    thin = 1 - .85 * ramp(.93, 1, v)                # the shell runs out thin behind: it ended in a cut 3 cm high
    lip = -.0045 * np.abs(np.sin(np.pi * 11 * v)) * ramp(.08, .2, v) * q ** 10      # each scute of the rim hangs a little of its own: the edge was one ruled line
    # (24 Dec, the look: the dome ran out at .955 of the half width and a flat brim stood out round it like a tray. It now comes down to the edge itself)
    dome = DOME(v) * (.90 * np.maximum(1 - q ** 2.2, 0) ** .92 + .10 * np.maximum(1 - q * 1.6, 0)) + .012 * ramp(1, .9, q) * thin
    add(np.stack([x, RIM(v) + lip + dome, np.broadcast_to(v, x.shape) - FRONT], -1), 0, None, (WIDE(v) * np.sign(s) * ACROSS(q), v), 0)
    # (24 Dec, the look, beside iNaturalist side views: across, the belly is a bowl with no edge to it. It leaves the rim's underside in a shallow groove and
    # rounds down to the middle; flat to half the width and then straight up, it was a plated wall. The shoulders and the thighs bulge out of it)
    flesh = .030 * np.exp(-((v - .19) / .075) ** 2 - ((q - .70) / .17) ** 2) + .014 * np.exp(-((v - .76) / .10) ** 2 - ((q - .60) / .22) ** 2)
    bowl = np.maximum(1 - (q / .90) ** 2.7, 0) ** .85
    low = np.maximum(KEEL(v) - .008, .002) * bowl + flesh * ramp(.93, .80, q) + .012 * ramp(1, .93, q) * thin - .005 * np.exp(-((q - .895) / .022) ** 2)
    add(np.stack([x, RIM(v) + lip - low, np.broadcast_to(v, x.shape) - FRONT], -1), 0, None, (x, v), 1)
    # the flippers: upper and lower faces, meeting in a round leading edge and a thin hind one
    n, m = int(110 * fine), int(34 * fine)
    r = (REACH * (.45 * np.sin(np.linspace(0, 1, n) * np.pi / 2) + .55 * np.linspace(0, 1, n)) * .9995)[:, None]      # (more even than it was: the lobes need points)
    t = ((1 - np.cos(np.linspace(0, np.pi, m))) / 2)[None]
    foil = np.maximum(t, 0) ** .5 * np.maximum(1 - t, 0) ** .8 / .47
    c = LEAD(r) + (TRAIL(r) - LEAD(r)) * t + HEM(r) * ramp(.55, 1, t)
    fan = np.sin(np.linspace(0, 1, int(60 * fine)) * np.pi / 2)[:, None]
    hc = np.interp(fan, [0, .2, .45, .7, .88, .97, 1], [.066, .066, .078, .092, .084, .052, .004])
    for side in (-1, 1):
        for face in (1, -1):
            add(np.stack(np.broadcast_arrays(side * r, face * THICK(r) * foil, c), -1), 1, None, (side * r, c + (.13 if face > 0 else .40)), 2)
            w = hc * (2 * t - 1) + .012 * fan
            y = face * .024 * (1 - fan * .85) * np.sqrt(np.maximum(1 - (2 * t - 1) ** 2, 0))
            add(np.stack(np.broadcast_arrays(side * (.5 + w), y, fan * HIND), -1), 2, None, (side * (w + (.16 if face > 0 else .46)), .62 + fan * HIND), 2)
        k = np.linspace(0, 1, 9)[:, None]                                # the claw on the leading edge
        a = np.linspace(0, 2 * np.pi, 9)[None]
        add(np.stack(np.broadcast_arrays(side * (.455 + .012 * k + .006 * (1 - k) * np.cos(a)), .005 * (1 - k) * np.sin(a), LEAD(.455) + .006 - .022 * k), -1), 1, [.30, .22, .12])
    # the head and neck: the top, and each side on a map that runs upwards
    h = np.concatenate([[0], .5 * np.linspace(0, 1, int(130 * fine)) ** 1.8 + .0002])[:, None]
    cut = np.radians(30)
    for a0, a1, skin in ((-cut, cut, 3), (cut, np.pi, 4), (-np.pi, -cut, 4)):
        a = np.linspace(a0, a1, int(64 * fine))[None]
        across = a if skin == 3 else -np.abs(a)
        add(skull(h, a), 3, None, (across * .2 / np.pi * HEAD_MAP, np.minimum(h * HEAD_MAP, 1.09)), skin)
    h0, w0 = EYE
    for side in (-1, 1):
        o = skull(np.array(h0), np.array(side * w0))
        e1 = skull(np.array(h0 + .004), np.array(side * w0)) - skull(np.array(h0 - .004), np.array(side * w0))
        e2 = skull(np.array(h0), np.array(side * (w0 - .06))) - skull(np.array(h0), np.array(side * (w0 + .06)))
        e1, e2 = e1 / np.linalg.norm(e1), e2 / np.linalg.norm(e2)
        out = np.cross(e1, e2)
        out *= np.sign(out[0] * side)
        g, b = np.meshgrid(np.linspace(0, np.pi, 22), np.linspace(0, 2 * np.pi, 30), indexing="ij")
        ball = (np.cos(g)[..., None] * out + (np.sin(g) * np.cos(b))[..., None] * e1 + (np.sin(g) * np.sin(b))[..., None] * e2)
        iris = ramp(.80, .92, np.cos(g))[..., None]
        glint = ramp(.985, .995, ball @ (out * .80 + e2 * .55 - e1 * .24))[..., None]
        add(o - out * .0125 + ball * .0215, 3, np.array([.045, .026, .012]) * (1 - iris) + .004 * iris + .55 * glint)
        g, b = np.meshgrid(np.linspace(0, 2 * np.pi, 44), np.linspace(0, 2 * np.pi, 14), indexing="ij")      # the lids: an almond ring, heavier above
        rx, ry = .0240, .0165 * (1 - .30 * np.abs(np.cos(g)) ** 3)
        # (24 Dec, the look: a round ring 1 cm thick stood proud of the head like a rubber seal. The lids are thin and lie nearly flush)
        fat = .0028 + .0016 * np.maximum(np.sin(g), 0)
        mid = o + (np.cos(g) * (rx + fat * np.cos(b)))[..., None] * e1 + (np.sin(g) * (ry + fat * np.cos(b)))[..., None] * e2 + (fat * np.sin(b) * .55 + .0002)[..., None] * out
        plate = .60 * ramp(.10, .55, np.abs(np.sin(g * 5 + .4)))[..., None] * ramp(-.2, .7, np.cos(b))[..., None]
        add(mid, 3, np.array([.30, .24, .15]) * (1 - plate) + np.array([.050, .034, .022]) * plate)
    out = {k: [] for k in ("points", "faces", "colours", "flat", "skin")}
    n = 0
    for p, f, col, flat, skin in parts:
        for k, val in zip(out, (p, f + n, col, flat, skin)):
            out[k].append(val)
        n += len(p)
    out = {k: np.concatenate(val) for k, val in out.items()}
    out["faces"] = out["faces"].astype(np.int32)
    return out


class Skin:
    """What bigtank_film.picture asks of an animal."""
    half, length, across = HALF, LENGTH, np.array([0, 0, 0, 0, 1])

    def __init__(self, fine=1.0, px=2048):
        from aquarium.tools.bigtank_turtle_skin import maps
        self.mesh = shape(fine)
        self.maps, self.relief = maps(px)
