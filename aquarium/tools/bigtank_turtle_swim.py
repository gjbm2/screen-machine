"""The big tank's green turtle as a body that swims by its own flippers (aquarium/service/world/swim.py). Nothing here sets where it is or how
fast it goes: the pose the shader draws (bigtank_turtle.posed of the wire record: the front flippers' beat, each side's effort and fold, the head's
look, the hind flippers' rudder) is cut into pieces, the pieces push on the water, and the turtle goes where that takes it.

Pieces, all rewritten from the drawn pose each step:
- the shell: SHELL stations along it, a blunt lifting body (its own mass, the water it carries sideways and up and down, cross-flow drag, form drag
  along itself, and the lift a flat body sheds along its tapering rear half);
- the head and neck: one small plate each way, turned as the head looks: a rudder and elevator at the front, with a long arm;
- each front flipper: STRIPS spanwise strips, each a lifting plate lying where the drawn flipper lies at that phase, with its twist. Their lift
  stalls (the core's plates do not: the cap is applied here, see `stall`);
- each hind flipper: two strips of a paddle, flat as drawn: an elevator when the drawn `lift` curls it, and a brake on the side it is swung to.

`Turtle`: the body. `Reflex`: what the turtle does with it to get what it wants (a turn rate, a speed, a climb): the turtle's Motor.
Sizes are bigtank_turtle's (shell lengths). Mass, drag and lift numbers: GUESS from the shape unless aquarium/handover/big-tank-propulsion.md says
otherwise; each is one named number below.
"""
from __future__ import annotations

import math

import numpy as np
from numba import njit

from aquarium.service.world import swim as W
from aquarium.tools import bigtank_turtle as T
from aquarium.tools.bigtank_shark_swim import current

SHELL = np.array([.07, .21, .36, .50, .64, .79, .93])        # along the shell, from its front edge
STRIPS = 8                                                   # along each front flipper
EDGES = np.linspace(.10, T.REACH, STRIPS + 1)
MID = (EDGES[1:] + EDGES[:-1]) / 2
HIND_AT = np.array([.09, .22])                               # along each hind flipper
HIND_DS = np.array([.15, .16])
PER = len(SHELL) + 1 + 2 * STRIPS + 2 * len(HIND_AT)

FULL = .80                    # how much of its box the shell's section fills
BODY_DRAG = .084              # form and skin drag along itself, on the frontal area: with SKIN, a glide loses 0.11 of its speed a metre (big-tank-propulsion.md 3.4 has 0.12)
SKIN = .0056                  # friction along a flipper, each face (big-tank-propulsion.md 3.4)
CROSS = 1.0                   # cross-flow drag of the shell, sideways and up and down
ROUND = .60                   # a short wide body carries less water than a long strip of the same width would
# BODY_DRAG and SKIN are 0.7 of the measured figures (owner, 27 Dec: 'extremely efficient swimmers ... increase max speed AND reduce average effort'; at half its dive after a breath came too late)
SLOPE = 4.5                   # a flipper strip's lift slope per radian (aspect ratio about 9 for the pair)
STALL = 1.0                   # the most a strip's attached lift gives, as a normal force coefficient (a beating flipper holds more than a still wing)
PLATE = 1.15                  # a plate broadside to the flow
METACENTRE = .005             # shell lengths: buoyancy above weight (the lungs lie under the top of the shell, but the shell's bone is up there too: GUESS)
LUNGS_AHEAD = .07             # shell lengths: the lungs lie ahead of the weight, under the front two thirds of the shell: light, its head comes up (GUESS)
STEER = 1.27                  # radians a second it turns, beating at its cruise, with everything hard over (measured in the free-swimming check)
SLIP = .8                     # how hard it steers out of a sideways slide: without it the round shell skids on and the skid turns it further
STRIDE = 2.0                  # shell lengths a beat carries it as it goes about, with its climbs and turns (2.4 straight ahead in open water): at a cruise its beat is then the film's, 3.6 s
LUNGS = .035                  # of its weight: how far it can make itself heavy or light with the air it holds
EASE = 1.0                    # hard over in a turn the inner front flipper does not beat at all: it is held out, and the turtle pivots about it
HURRY = 1.6                   # and the outer one beats this much quicker, in the hardest turn
SOFT, SOFT_AT = .5, .8        # from rest its strokes begin at SOFT of their size, and are full by SOFT_AT of its cruise
START = .85                   # of the beat: where a beat begins from a full glide: flippers raised, then the down stroke (a held flipper shows no phase)
DAMP = 2.0                    # how hard its head and flippers answer its own nodding (seconds)
CLEAR = .10                   # metres in front of the glass at which it begins to press on whatever leans on it
NEUTRAL = .12                 # of the lungs' reach (about 5 newtons for a metre of shell): swimming it is neutral, and trims out a drift up or down with no more than this
HOLD = 4.0                    # how quickly a beat fades into the glide and grows out of it (1/s; no sudden stop or start: two thirds in half a second)
KEEN = 3.0                    # how hard it answers a turn that is not yet what it asked for
PLUNGE, PLUNGE_FROM = 1.0, .5   # beats a second of a metre of shell going down from its breath (60 to 80 a minute: Hays and others 2007), and where in the beat it begins:
                                # flippers up first, hard, which presses its front down, and then the down stroke drives it (film: REpcvnGY958, 53gHd3N8m-o)
DOWNS, LEAD, FRONT_DOWN = .4, 0.0, 4.0    # its down strokes in that are this much of the up strokes (whole ones throw its nose up again), and how hard it holds the flippers'
                                # front edges down until its nose is as far down as it means to go
UPRIGHT = .7                   # and how much less it leans in the hardest: round on the outer flipper, not on its lean
BANK, BANKED = 3.2, .9       # it leans into a turn: the sine of its lean for each radian a second it means to turn, and the most
ROLL, ROLL_DAMP = .8, .8     # how hard the flippers' edges (and the head) go over for a lean it has not got yet, and against its own rolling
PULL = 1.5                    # leaning, it looks up into the turn, and more until it turns as it means to: the flippers' lift, now pointing inwards, pulls it round
ACROSS = .8                   # leaning, its nose is kept from dropping, or rising, partly by its hind feet: what is up for the tank is then partly sideways for it
NOSE = 1.0                    # how far its head and its flippers' edges go up or down for each radian its nose is off
FIRST = 1.1         # radians: with no way on, its head and its flippers' front edges go down this far ahead of the down stroke, which then pushes it along and not its nose up
QUICKEN, SWING, LOOKS = .35, .25, .18    # seconds: how its beat's rate, its hind feet's swing and its look change: moved by an acceleration, never set (_come)
STILL = .99                   # this far into the glide's hold a flipper shows no phase, and the next beat may begin at its own (START)
RUDDER = .6                   # how far its hind feet swing to the side it turns to, hard over (radians)
INNER = .4                    # only a turn harder than this share of all it has is made with a weaker inner stroke: that alone would roll it outwards
SWELL = 2.0                   # how quickly a stroke grows or shrinks (1/s)
BUMP, WALL = .04, 4.0         # metres between two skins at which they touch and the turtle is pressed away: contact, and it should never come to that; how stiffly (radians a second, critically damped)
BREATH = .30                  # radians: the nose-up angle it holds while its head is out to breathe
LAID = .6                     # the fold of its front flippers lying on the sand: folded right back, the drawn flipper's tip hangs 2 cm below its belly


def _cross(a, b):
    return np.stack([a[..., 1] * b[..., 2] - a[..., 2] * b[..., 1], a[..., 2] * b[..., 0] - a[..., 0] * b[..., 2], a[..., 0] * b[..., 1] - a[..., 1] * b[..., 0]], -1)


def _unit(a):
    return a / np.sqrt((a * a).sum(-1, keepdims=True))


def _shell_numbers():
    """Per station, in shell lengths: (ds, width, height, middle's height)."""
    v = SHELL
    ds = np.gradient(v)
    wide = 2 * T.WIDE(v)
    top = T.RIM(v) + T.DOME(v) + .012
    low = T.RIM(v) - T.KEEL(v) - .012
    return ds, wide, top - low, (top + low) / 2


_DS, _WIDE, _TALL, _MIDDLE = _shell_numbers()
_CHORD_MID = (T.TRAIL(MID) + T.LEAD(MID)) / 2
_I = np.clip(np.searchsorted(T.R, MID) - 1, 0, len(T.R) - 2)
_F = (MID - T.R[_I]) / T.R[1]


# ------------------------------------------------------------------------------------------------- the compiled loop
# One step of every turtle costs a few tens of microseconds here; the same arithmetic in numpy (aquarium/service/tests/turtle_plain.py, kept as
# the reference: test_swim.py holds the two together to 1e-8 over 600 steps) cost 2 ms. Everything the loops read of the drawn turtle is handed
# in as arrays (_K): a cached compile would not see a number change in another file.

def _consts():
    late = .045 * np.clip((T.R - T.ARM) / T.FORE, 0, 1) ** 1.5              # the outer flipper follows a little behind (bigtank_turtle._flipper)
    grid = np.stack([late, T.ramp(.06, .36, T.R), T.ramp(.05, .34, T.R), 1 - T.ramp(T.CLEAR[0], T.CLEAR[1], T.R), T.SHOULDER[1] + T.CLEAR[2] * T.R])
    vec = np.array([T.UPPER, T.SHOULDER, T.HIP, T.GLIDING[0], T.FOLDED[0], T.GLIDING[1], T.FOLDED[1]], float)
    num = np.array([T.FRONT, T.FORE, T.ARM, T.R[1], T.HIND, T.LOOK[0], T.LOOK[1], T.RUDDER, T.TRIM[0], T.TRIM[1], float(T.HY(.13)), T.SNOUT + .13, .01,
                    T.GLIDING[2], T.FOLDED[2], T.GLIDE_AT, *T.TWIST[1], *T.FEET], float)
    shell = np.stack([SHELL, _MIDDLE, _TALL, _WIDE])
    return tuple(np.ascontiguousarray(a) for a in (T.DIR.astype(float), T.ELBOW.astype(float), vec, num, grid, shell, _I.astype(np.int64),
                                                   np.stack([_F, _CHORD_MID]), HIND_AT.astype(float), _REACHES))


def _reaches():
    """How far each limb piece's blade reaches from its middle, shell lengths: [0] along the piece's `t`, [1] along its `b`. The sand, the air and
    the glass meet a blade's edge, not its middle."""
    out, h = np.zeros((2, PER)), len(SHELL) + 1
    for side in (0, 1):
        f = slice(h + side * STRIPS, h + (side + 1) * STRIPS)              # a front flipper's strip: t across the blade, b along it
        out[0, f], out[1, f] = (T.TRAIL(MID) - T.LEAD(MID)) / 2, np.diff(EDGES) / 2
        g = slice(h + 2 * STRIPS + side * len(HIND_AT), h + 2 * STRIPS + (side + 1) * len(HIND_AT))      # a hind flipper's: t along it, b across
        out[0, g], out[1, g] = HIND_DS / 2, np.interp(HIND_AT / T.HIND, [0, .2, .45, .7, .88, .97, 1], [.066, .066, .078, .092, .084, .052, .004])
    return out


_REACHES = _reaches()
_K = _consts()


@njit(cache=True)
def _ramp(a, b, x):
    t = min(max((x - a) / (b - a), 0.0), 1.0)
    return t * t * (3 - 2 * t)


@njit(cache=True)
def _neck(x, y, z, lx, ly, front):
    """bigtank_turtle.stroke's part 3: the neck bends as an arc, the head beyond it stays straight."""
    base, bend = -front + .10, .20
    d = max(base - z, 0.0)
    k = max(math.hypot(lx, ly), 1e-6)
    ux, uy = lx / k, ly / k
    th, rad, far = k * min(d / bend, 1.0), bend / k, max(d - bend, 0.0)
    fwd, off = rad * math.sin(th) + far * math.cos(th), rad * (1 - math.cos(th)) + far * math.sin(th)
    s = x * ux + y * uy
    g = off + s * (math.cos(th) - 1)
    return x + ux * g, y + uy * g, (base - fwd + s * math.sin(th)) if d > 0 else z


@njit(cache=True)
def _frame(q0, q1, q2, out):
    """A place, a step along and a step across -> out[0] along, out[1] = unit((across) x (along))."""
    tx, ty, tz = q1[0] - q0[0], q1[1] - q0[1], q1[2] - q0[2]
    m = math.sqrt(tx * tx + ty * ty + tz * tz)
    tx, ty, tz = tx / m, ty / m, tz / m
    ax, ay, az = q2[0] - q0[0], q2[1] - q0[1], q2[2] - q0[2]
    nx, ny, nz = ay * tz - az * ty, az * tx - ax * tz, ax * ty - ay * tx
    m = math.sqrt(nx * nx + ny * ny + nz * nz)
    out[0, 0], out[0, 1], out[0, 2] = tx, ty, tz
    out[1, 0], out[1, 1], out[1, 2] = nx / m, ny / m, nz / m


@njit(cache=True)
def _shape(L, phase, held, rudder, effort, fold, look, DIR, ELB, VEC, NUM, GRID, SHL, IDX, STR, HAT, new):
    """Every turtle's pieces from its pose, in its own axes: new[0] places, new[1] along, new[2] and new[3] the two ways across. The pose is
    read as the shader reads the wire record (bigtank_turtle.record with own, then posed), and laid out as bigtank_turtle.stroke lays it."""
    ns, strips, nh, nr = SHL.shape[1], STR.shape[1], HAT.shape[0], GRID.shape[1]
    per = ns + 1 + 2 * strips + 2 * nh
    FRONT, FORE, ARM, R1, HIND, LOOKX, LOOKY, RUD, TRIMA, TRIMU, HY, ZS, E = NUM[0], NUM[1], NUM[2], NUM[3], NUM[4], NUM[5], NUM[6], NUM[7], NUM[8], NUM[9], NUM[10], NUM[11], NUM[12]
    D, line, CC, NN = np.empty((nr, 3)), np.empty((nr, 3)), np.empty((nr, 3)), np.empty((nr, 3))
    q0, q1, q2, fr, d, e, u = np.empty(3), np.empty(3), np.empty(3), np.empty((2, 3)), np.empty(3), np.empty(3), np.empty(3)
    r, t, n, b = new[0], new[1], new[2], new[3]
    two_pi = 2 * math.pi
    for i in range(L.shape[0]):
        o, Li, ph = i * per, L[i], phase[i]
        # the record, and the pose read back from it
        top, most = max(effort[i, 0], effort[i, 1]), max(fold[i, 0], fold[i, 1])
        bal = (fold[i, 1] - fold[i, 0]) / most if most > .02 else 0.0
        amp, bend = top * (1 - held[i]), (effort[i, 1] - effort[i, 0]) / max(top, 1e-4)
        pect = (1 + .125 * bal) % 1.0
        bal = min(max(((pect + .5) % 1.0 - .5) * 8, -1.0), 1.0)
        fo0, fo1 = most * (1 - max(bal, 0.0)), most * (1 + min(bal, 0.0))
        flat = min(fo0, fo1) ** 1.5
        lx, ly, rud = look[i, 0] / LOOKX * LOOKX, look[i, 1] / LOOKY * LOOKY, rudder[i] / RUD * RUD
        left, right = amp * (1 - max(bend, 0.0)), amp * (1 + min(bend, 0.0))
        lift, spread = .45 * ly * (1 - flat) - .06 * flat, NUM[22] + (NUM[23] - NUM[22]) * flat
        up, aside = TRIMU * ly * (1 - flat), TRIMA * lx * (1 - flat)
        # the shell
        for j in range(ns):
            r[o + j, 0], r[o + j, 1], r[o + j, 2] = 0.0, SHL[1, j] * Li, (SHL[0, j] - FRONT) * Li
            t[o + j, 0], t[o + j, 1], t[o + j, 2] = 0.0, 0.0, 1.0
            n[o + j, 0], n[o + j, 1], n[o + j, 2] = 1.0, 0.0, 0.0
            b[o + j, 0], b[o + j, 1], b[o + j, 2] = 0.0, 1.0, 0.0
        # the head: its length toward the tail, its top
        h = o + ns
        q0[0], q0[1], q0[2] = _neck(0.0, HY, ZS, lx, ly, FRONT)
        q1[0], q1[1], q1[2] = _neck(0.0, HY, ZS + E, lx, ly, FRONT)
        q2[0], q2[1], q2[2] = _neck(E, HY, ZS, lx, ly, FRONT)
        _frame(q0, q1, q2, fr)
        s = -1.0 if fr[1, 1] < 0 else 1.0
        for k in range(3):
            r[h, k], t[h, k], b[h, k] = q0[k] * Li, fr[0, k], fr[1, k] * s
        n[h, 0] = b[h, 1] * t[h, 2] - b[h, 2] * t[h, 1]
        n[h, 1] = b[h, 2] * t[h, 0] - b[h, 0] * t[h, 2]
        n[h, 2] = b[h, 0] * t[h, 1] - b[h, 1] * t[h, 0]
        for sd in range(2):
            side = -1.0 if sd == 0 else 1.0
            am = left if sd == 0 else right
            fo = fo0 if sd == 0 else fo1
            trim = up + aside if sd == 0 else up - aside
            # a front flipper (bigtank_turtle._flipper): its line and frame at each station, then the strips between
            gtw = NUM[13] + (NUM[14] - NUM[13]) * fo
            for j in range(nr):
                turns = ph - GRID[0, j]
                a = two_pi * turns
                c1, s1 = math.cos(a), math.sin(a)                                  # and of twice, three and four times the angle, from these
                c2, s2 = c1 * c1 - s1 * s1, 2 * s1 * c1
                c3, s3, c4, s4 = c2 * c1 - s2 * s1, s2 * c1 + c2 * s1, c2 * c2 - s2 * s2, 2 * s2 * c2
                p = turns % 1.0
                p += 1.0 if p < NUM[21] - 1 else 0.0                               # (the turn over may run on past the beat's start)
                back = _ramp(NUM[18], NUM[19], p) - _ramp(NUM[20], NUM[21], p)
                tw = math.radians(NUM[16] - NUM[17] * back)
                m = 0.0
                for k in range(3):
                    dk = DIR[0, k] + c1 * DIR[1, k] + s1 * DIR[2, k] + c2 * DIR[3, k] + s2 * DIR[4, k] + c3 * DIR[5, k] + s3 * DIR[6, k] + c4 * DIR[7, k] + s4 * DIR[8, k]
                    ek = VEC[0, k] + FORE * (ELB[0, k] + c1 * ELB[1, k] + s1 * ELB[2, k] + c2 * ELB[3, k] + s2 * ELB[4, k])
                    gd = VEC[3, k] + (VEC[4, k] - VEC[3, k]) * fo
                    ge = VEC[5, k] + (VEC[6, k] - VEC[5, k]) * fo
                    d[k], e[k] = gd + (dk - gd) * am, ge + (ek - ge) * am
                    m += d[k] * d[k]
                tw = gtw + (tw - gtw) * am
                tw -= trim * (1.0 if trim >= 0 else 1 - am * (1 - back))
                m = math.sqrt(m)
                if j == 0:
                    u[0], u[1], u[2] = e[0] / ARM, e[1] / ARM, e[2] / ARM
                bl = GRID[1, j]
                x, y, z = u[0] * (1 - bl) + d[0] / m * bl, u[1] * (1 - bl) + d[1] / m * bl, u[2] * (1 - bl) + d[2] / m * bl
                m = math.sqrt(x * x + y * y + z * z)
                x, y, z = x / m, y / m, z / m
                D[j, 0], D[j, 1], D[j, 2] = x, y, z
                hh = max(math.hypot(x, y), 1e-3)
                co, si = x / hh, y / hh
                ct, st = math.cos(tw * GRID[2, j]), math.sin(tw * GRID[2, j])
                CC[j, 0], CC[j, 1], CC[j, 2] = -z * co * ct - si * st, -z * si * ct + co * st, hh * ct
                NN[j, 0], NN[j, 1], NN[j, 2] = -si * ct + z * co * st, co * ct + z * si * st, -hh * st
            ax = ay = az = 0.0
            line[0, 0], line[0, 1], line[0, 2] = VEC[1, 0], VEC[1, 1], VEC[1, 2]
            for j in range(1, nr):
                ax += (D[j, 0] + D[j - 1, 0]) / 2 * R1
                ay += (D[j, 1] + D[j - 1, 1]) / 2 * R1
                az += (D[j, 2] + D[j - 1, 2]) / 2 * R1
                line[j, 0], line[j, 1], line[j, 2] = ax + VEC[1, 0], ay + VEC[1, 1], az + VEC[1, 2]
                line[j, 1] -= max(line[j, 1] - GRID[4, j], 0.0) * GRID[3, j]       # pressed down under the shell (bigtank_turtle.clear)
            for m_ in range(strips):
                j, f, row = IDX[m_], STR[0, m_], h + 1 + sd * strips + m_
                cx, cy, cz = CC[j, 0] + (CC[j + 1, 0] - CC[j, 0]) * f, CC[j, 1] + (CC[j + 1, 1] - CC[j, 1]) * f, CC[j, 2] + (CC[j + 1, 2] - CC[j, 2]) * f
                m = math.sqrt(cx * cx + cy * cy + cz * cz)
                cx, cy, cz = cx / m, cy / m, cz / m
                nx, ny, nz = NN[j, 0] + (NN[j + 1, 0] - NN[j, 0]) * f, NN[j, 1] + (NN[j + 1, 1] - NN[j, 1]) * f, NN[j, 2] + (NN[j + 1, 2] - NN[j, 2]) * f
                m = math.sqrt(nx * nx + ny * ny + nz * nz)
                nx, ny, nz = nx / m, ny / m, nz / m
                r[row, 0] = (line[j, 0] + (line[j + 1, 0] - line[j, 0]) * f + cx * STR[1, m_]) * side * Li
                r[row, 1] = (line[j, 1] + (line[j + 1, 1] - line[j, 1]) * f + cy * STR[1, m_]) * Li
                r[row, 2] = (line[j, 2] + (line[j + 1, 2] - line[j, 2]) * f + cz * STR[1, m_]) * Li
                cx, nx = cx * side, nx * side
                t[row, 0], t[row, 1], t[row, 2] = cx, cy, cz
                n[row, 0], n[row, 1], n[row, 2] = nx, ny, nz
                b[row, 0], b[row, 1], b[row, 2] = cy * nz - cz * ny, cz * nx - cx * nz, cx * ny - cy * nx
            # a hind flipper (stroke's part 2): a flat paddle swung, spread and curled
            a = side * (spread + .05 * math.sin(two_pi * ph) * am) + rud
            upp = lift + .10 * math.cos(two_pi * ph) * am
            sa, ca = math.sin(a), math.cos(a)
            for m_ in range(nh):
                row = h + 1 + 2 * strips + sd * nh + m_
                for which in range(3):
                    l = HAT[m_] + (E if which == 1 else 0.0)
                    c = E if which == 2 else 0.0
                    tl = NUM[24] * _ramp(0.0, .10, l) * max(1 - 2.2 * flat, 0.0)
                    y = -c * math.sin(tl) + upp * l * l / HIND * .8 - .02 * l / HIND
                    c *= math.cos(tl)
                    q = q0 if which == 0 else q1 if which == 1 else q2
                    q[0], q[1], q[2] = side * VEC[2, 0] + sa * l + side * c * ca, VEC[2, 1] + y, VEC[2, 2] + ca * l - side * c * sa
                _frame(q0, q1, q2, fr)
                for k in range(3):
                    r[row, k], t[row, k], n[row, k] = q0[k] * Li, fr[0, k], fr[1, k]
                b[row, 0] = t[row, 1] * n[row, 2] - t[row, 2] * n[row, 1]
                b[row, 1] = t[row, 2] * n[row, 0] - t[row, 0] * n[row, 2]
                b[row, 2] = t[row, 0] * n[row, 1] - t[row, 1] * n[row, 0]


@njit(cache=True)
def _place(stall, R, xi, who, dt, was, new, pr, pt, pn, pb, ln, ln0, slope, attack, most):
    """The new pieces into the body. With `stall`: first cap each plate's lift by how it met the water in the step just gone (its own speed
    through the water, and how its piece moved on the body), against the frame it had then."""
    per = pr.shape[0] // who.shape[0]
    for i in range(who.shape[0]):
        if stall:
            Rm, x = R[who[i]], xi[who[i]]
            vx, vy, vz = Rm[0, 0] * x[0] + Rm[1, 0] * x[1] + Rm[2, 0] * x[2], Rm[0, 1] * x[0] + Rm[1, 1] * x[1] + Rm[2, 1] * x[2], Rm[0, 2] * x[0] + Rm[1, 2] * x[1] + Rm[2, 2] * x[2]
            wx, wy, wz = Rm[0, 0] * x[3] + Rm[1, 0] * x[4] + Rm[2, 0] * x[5], Rm[0, 1] * x[3] + Rm[1, 1] * x[4] + Rm[2, 1] * x[5], Rm[0, 2] * x[3] + Rm[1, 2] * x[4] + Rm[2, 2] * x[5]
            for e in range(i * per, (i + 1) * per):
                ux = vx + wy * was[e, 2] - wz * was[e, 1] + (new[0, e, 0] - was[e, 0]) / dt
                uy = vy + wz * was[e, 0] - wx * was[e, 2] + (new[0, e, 1] - was[e, 1]) / dt
                uz = vz + wx * was[e, 1] - wy * was[e, 0] + (new[0, e, 2] - was[e, 2]) / dt
                vt, vn = ux * pt[e, 0] + uy * pt[e, 1] + uz * pt[e, 2], ux * pn[e, 0] + uy * pn[e, 1] + uz * pn[e, 2]
                attack[e] = math.atan2(vn, abs(vt))
                want = slope[e] * abs(vt * vn) / max(vt * vt + vn * vn, 1e-9)        # sin x cos of the angle of attack
                ln[e] = ln0[e] * (most / max(want, 1e-9) if want > most else 1.0)
    for e in range(pr.shape[0]):
        for k in range(3):
            was[e, k] = new[0, e, k]
            pr[e, k], pt[e, k], pn[e, k], pb[e, k] = new[0, e, k], new[1, e, k], new[2, e, k], new[3, e, k]


@njit(cache=True)
def _sense(R, xi, who, dt, lag, fresh, fwd, now, u, pitch, roll, rates, rise, path, side):
    for i in range(who.shape[0]):
        Rm, x = R[who[i]], xi[who[i]]
        k = 1.0 if fresh else min(dt / .6, 1.0)                              # its own feel of where it points: evened over half a second
        m = 0.0
        for c in range(3):
            fwd[i, c] += (-Rm[c, 2] - fwd[i, c]) * k
            m += fwd[i, c] * fwd[i, c]
        m = math.sqrt(m)
        for c in range(3):
            fwd[i, c] /= m
        now[i] = -(x[0] * Rm[0, 2] + x[1] * Rm[1, 2] + x[2] * Rm[2, 2])
        u[i] += (now[i] - u[i]) * min(dt / 1.5, 1.0)
        pitch[i] = math.asin(min(max(fwd[i, 1], -1.0), 1.0))
        roll[i] = math.asin(min(max(Rm[1, 0], -1.0), 1.0))
        late = 1.0 if fresh else min(dt / lag, 1.0)                          # felt a little late: a reflex answering the very last step's rate would chatter
        for c in range(3):                                                   # about its own right, up and tail axes
            rates[i, c] += (Rm[0, c] * x[3] + Rm[1, c] * x[4] + Rm[2, c] * x[5] - rates[i, c]) * late
        rise[i] = x[1]
        path[i] += (math.atan2(rise[i], max(u[i], .12)) - path[i]) * min(dt / 3.0, 1.0)       # the slope it is really going along, over a beat
        sd = x[0] * Rm[0, 0] + x[1] * Rm[1, 0] + x[2] * Rm[2, 0]             # how fast it is sliding to its right
        side[i] += (sd - side[i]) * (1.0 if fresh else min(dt / .5, 1.0))


@njit(cache=True)
def _come(state, going, i, k, goal, ease, dt):
    """state[i, k] towards `goal` as a mass on a well damped spring goes (`ease`: the spring's time, seconds): moved by an acceleration, never set."""
    going[i, k] += ((goal - state[i, k]) / ease - 2 * going[i, k]) * dt / ease
    state[i, k] += going[i, k] * dt


@njit(cache=True)
def _act(dt, who, turn, speed, climb, hang, settle, breathe, plunge, wfold, calm, gaze, lift, room, beating, ease, swell, hz, moves, air, nod, u, now, pitch, roll, rates, rise, path, side,
         phase, held, rudder, effort, fold, look, L, mass, sink, NUM, RX):
    """What each turtle does with its body this step to get what it wants (Reflex.act has the words)."""
    GLIDE_AT = NUM[15]
    hz0, slow, quick, burst, STRIDE_, STEER_, SLIP_, LUNGS_, G = RX[0], RX[1], RX[2], RX[3], RX[4], RX[5], RX[6], RX[7], RX[8]
    EASE_, SOFT_, SOFT_AT_, u0, BREATH_, HURRY_, START_, DAMP_, LAID_, HOLD_, ACROSS_, TRIM_, SWELL_, KEEN_ = RX[10], RX[11], RX[12], RX[13], RX[14], RX[15], RX[16], RX[17], RX[18], RX[19], RX[20], RX[21], RX[22], RX[23]
    BANK_, BANKED_, ROLL_, ROLLD_, PULL_, INNER_ = RX[24], RX[25], RX[26], RX[27], RX[28], RX[29]
    for i in range(who.shape[0]):
        still = hang[i] or settle[i] or breathe[i]
        want = 0.0 if still else max(speed[i], 0.0)
        tilt, nose = math.sin(roll[i]), math.sin(pitch[i])
        right = -(tilt * rates[i, 0] + math.sqrt(max(1 - tilt * tilt - nose * nose, 0.0)) * rates[i, 1] - nose * rates[i, 2])                                                                 # how fast it is turning to the right now
        slip = side[i] / max(abs(u[i]), .15)                                                 # sliding sideways, it turns its nose the way it is really going
        short = turn[i] - right                                                              # how much of the turn it means to make is still missing
        p_err = (BREATH_ if breathe[i] else 0.0 if still else climb[i]) - pitch[i]
        nod[i] = min(max(nod[i] + .5 * (p_err if still else climb[i] - path[i]) * dt, -.15), .15)   # a beat sinks it a little: it holds its nose up by what that takes
        up = RX[31] * p_err + nod[i]
        over, flat = (0.0, 1.0) if still else (-tilt, math.sqrt(1 - tilt * tilt))            # its lean to the right: the sine, and the cosine
        lean = min(max((turn[i] / STEER_ + KEEN_ * short) * flat + SLIP_ * slip - ACROSS_ * up * over, -1.0), 1.0)    # what the turn takes, and more until it turns as it means to
        hard = math.copysign(max(abs(lean) - INNER_, 0.0) / (1 - INNER_), lean)                 # the part of it that takes a one-sided stroke
        if plunge[i]:
            hard = 0.0                                                                       # straight down, both flippers alike
        brisk = min(max(want / (.8 * u0 * L[i]), .35), 1.0)                                  # going slowly it strokes less often and smaller: 1 from most of its cruise up
        # beats and glides: it stops after a whole beat, and the beat's rate and size fade together, out of a stroke and into one (HOLD)
        before = math.floor(phase[i] - GLIDE_AT)
        rate = burst * want / (STRIDE_ * L[i]) * (1.12 if climb[i] > .25 else 1.0)             # beats a second that would carry it a little faster than it wants
        rate = min(max(rate, slow * hz0), quick * hz0) * (1 + HURRY_ * hard * hard)             # and quicker, hard over in a turn
        if plunge[i]:
            rate = RX[34] / L[i]
        _come(hz, moves[0], i, 0, rate, .12 if plunge[i] else .2 if hz[i, 0] > 1.3 * rate else RX[39], dt)     # (a hurried beat is soon given up)
        phase[i] += max(hz[i, 0], 0.0) * (1 - held[i]) * dt
        done = beating[i] and math.floor(phase[i] - GLIDE_AT) > before
        off = hard != 0                                                                      # hard over it needs strokes; any easier turn it makes in the glide, on its lean and its hind feet
        if done and not plunge[i] and ((u[i] > 1.04 * want and not off) or still):
            beating[i] = False
        if breathe[i]:
            beating[i] = False                                                               # its head is out: the flippers stop where they are and settle
        if (not beating[i]) and (now[i] < (.50 + .30 * brisk) * want or off or plunge[i]) and not still:
            beating[i] = True
            if START_ >= 0 and held[i] > RX[42]:                                                # from a full glide the beat may begin anywhere: the held flipper shows no phase
                phase[i] = math.floor(phase[i]) + (RX[35] if plunge[i] else START_)
        ease[i] += (HOLD_ * HOLD_ * ((0.0 if beating[i] else 1.0) - held[i]) - 2 * HOLD_ * ease[i]) * dt
        held[i] = min(max(held[i] + ease[i] * dt, 0.0), 1.0)
        # the turn
        gone = max(min(max(u[i] / (SOFT_AT_ * u0 * L[i]), 0.0), 1.0), abs(hard))                # 0 from rest .. 1 under way; a hard turn takes full strokes at any speed
        soft = (SOFT_ + (1 - SOFT_) * gone) * max(.5 + .5 * brisk, abs(hard)) * room[i]                                        # its first strokes from rest are small: a full one there only throws its nose
                                                                                             # about; and small where there is no room for them (the sand, the surface)
        if want > .05 and hard == 0:                                                         # going faster than it wants, as after a dive, its strokes are small
            less = min(max(1 - 2 * (u[i] / want - (.9 if plunge[i] else 1.2)), .3), 1.0)
        else:
            less = 1.0
        soft *= less
        if plunge[i]:
            f = phase[i] + RX[38]
            f -= math.floor(f)
            soft = less * room[i] * (RX[36] + (1 - RX[36]) * (.5 + .5 * math.cos(2 * math.pi * (f - .70))))      # the up stroke whole, the down stroke not
        grow = SWELL_ * (4.0 if plunge[i] else 1.0)
        for c in range(2):                                                                   # and a stroke grows and shrinks without a kink
            take = soft * (1 + min(hard if c == 0 else -hard, 0.0) * EASE_) * (1 - .9 * wfold[i, c])
            swell[i, c] += (grow * grow * (take - effort[i, c]) - 2 * grow * swell[i, c]) * dt
            effort[i, c] = max(effort[i, c] + swell[i, c] * dt, 0.0)
        for c in range(2):                                                                   # settling, its flippers go back as far as lies flat on the sand
            _come(fold, moves[1], i, c, LAID_ if settle[i] else wfold[i, c], .4, dt)
        _come(rudder, moves[2], i, 0, RX[30] * lean * (1 - max(min(fold[i, 0], fold[i, 1]), 0.0) ** 1.5), RX[40], dt)
        # the head: into the turn, and up or down for the climb; the hind flippers follow its look up
        most = BANKED_ - RX[33] * hard * hard
        bank = 0.0 if still else min(max(BANK_ * (turn[i] + .7 * short), -most), most)     # it leans into the turn ...
        if plunge[i]:
            bank = 0.0
        a0 = min(max(ROLL_ * (bank + tilt) + ROLLD_ * rates[i, 2], -.55), .55)
        if plunge[i]:                                                                        # levelling itself must not take the reach that puts its nose down
            a0 = min(max(a0, -.2), .2)
        a1 = up * flat + PULL_ * (turn[i] + short) * over - DAMP_ * (rates[i, 0] - turn[i] * over) + (.45 if breathe[i] else 0.0)      # ... and looks up into it
        if not still:                                                                        # with no way on, front edges down before the stroke, not after its nose has gone up; not on the sand, which it would dig into
            a1 -= room[i] * RX[32] * (1 - min(max(u[i] / (SOFT_AT_ * u0 * L[i]), 0.0), 1.0)) * (1 - held[i])
        if plunge[i]:
            a1 = RX[37] * (climb[i] - .15 - pitch[i])
        a1 = min(max(a1, -.5), .5)
        if calm[i]:
            a0, a1 = gaze[i, 0], gaze[i, 1]
        k = .15 if plunge[i] else .5 if calm[i] else RX[41]
        _come(look, moves[3], i, 0, a0, k, dt)
        _come(look, moves[3], i, 1, a1, k, dt)
        # the lungs: swimming, it is trimmed level and climbs by its flippers
        heavy = .35 if settle[i] else -.6 if breathe[i] else min(max(2.5 * rise[i], -1.0), 1.0) if hang[i] else min(max(4.0 * u[i] * (path[i] - climb[i]), -TRIM_), TRIM_) - lift[i]
        air[i] += min(max(heavy - air[i], -dt / 3), dt / 3)
        sink[who[i]] = air[i] * LUNGS_ * mass[i] * G


@njit(cache=True)
def _push(R, X, xi, who, pr, pt, pb, mu, L, mass, air, floor, surface, glass, walls, SHL, REACH, RX, out, low, nose):
    """Each turtle's pushes on its pieces for Swim.step(push=), newtons, world: where the lungs' lift really acts (ahead of the weight), and with
    `walls` the sand's, the air's and the glass's (bit 1, 2, 4): a firm bed with grip under whatever touches it, the weight of whatever is lifted out
    of the water, and a pane that gives two centimetres and never pulls. Nothing is moved: these are forces. Returns the hardest of them;
    low[i]: the lowest point of each turtle; nose[i]: how high its nostrils are."""
    ns = SHL.shape[1]
    per = pr.shape[0] // who.shape[0]
    LUNGS_, G, AHEAD = RX[7], RX[8], RX[9]
    worst = 0.0
    for i in range(who.shape[0]):
        Rm, Xm, x, o = R[who[i]], X[who[i]], xi[who[i]], i * per
        share = mass[i] * G / ns
        low[i] = 1e9
        for j in range(per):
            e = o + j
            rx = Rm[0, 0] * pr[e, 0] + Rm[0, 1] * pr[e, 1] + Rm[0, 2] * pr[e, 2]
            ry = Rm[1, 0] * pr[e, 0] + Rm[1, 1] * pr[e, 1] + Rm[1, 2] * pr[e, 2]
            rz = Rm[2, 0] * pr[e, 0] + Rm[2, 1] * pr[e, 1] + Rm[2, 2] * pr[e, 2]
            y = Xm[1] + ry
            vx, vy, vz = x[0] + x[4] * rz - x[5] * ry, x[1] + x[5] * rx - x[3] * rz, x[2] + x[3] * ry - x[4] * rx
            if j < ns:
                half, wide = SHL[2, j] * L[i] / 2, SHL[3, j] * L[i] / 2
            elif j == ns:
                half = wide = .06 * L[i]
            else:                                                            # a blade: as far down, and towards the glass, as its edges reach as it lies
                ty = Rm[1, 0] * pt[e, 0] + Rm[1, 1] * pt[e, 1] + Rm[1, 2] * pt[e, 2]
                by = Rm[1, 0] * pb[e, 0] + Rm[1, 1] * pb[e, 1] + Rm[1, 2] * pb[e, 2]
                tz = Rm[2, 0] * pt[e, 0] + Rm[2, 1] * pt[e, 1] + Rm[2, 2] * pt[e, 2]
                bz = Rm[2, 0] * pb[e, 0] + Rm[2, 1] * pb[e, 1] + Rm[2, 2] * pb[e, 2]
                half = (.005 + REACH[0, j] * abs(ty) + REACH[1, j] * abs(by)) * L[i]
                wide = (.005 + REACH[0, j] * abs(tz) + REACH[1, j] * abs(bz)) * L[i]
            px = py = pz = 0.0
            low[i] = min(low[i], y - half)
            if walls & 1:
                deep = max(floor - (y - half), 0.0)
                if deep > 0:
                    py += share * (deep / .01) - 60.0 * vy                   # a centimetre of give carries its share of the weight
                    px -= 40.0 * vx
                    pz -= 40.0 * vz
            if walls & 2:
                py -= mu[e] * G * min(max((y + half - surface) / (2 * half), 0.0), 1.0)
            if walls & 4:                                                    # z: the glass stands at `glass`, the water behind it (z below)
                deep = max(Xm[2] + rz + wide - glass, 0.0)
                if deep > 0:
                    pz -= max(share * (deep / .02) + 60.0 * vz, 0.0)
            out[e, 0], out[e, 1], out[e, 2] = px, py, pz
        e = o + ns                                                                             # the nostrils: on top of the snout, ahead of the head's middle
        hx, hy, hz_ = pr[e, 0] + (.03 * pb[e, 0] - .12 * pt[e, 0]) * L[i], pr[e, 1] + (.03 * pb[e, 1] - .12 * pt[e, 1]) * L[i], pr[e, 2] + (.03 * pb[e, 2] - .12 * pt[e, 2]) * L[i]
        nose[i] = Xm[1] + Rm[1, 0] * hx + Rm[1, 1] * hy + Rm[1, 2] * hz_
        level = math.sqrt(min(max(1 - Rm[1, 2] ** 2, .09), 1.0))                               # how far from upright its length lies
        arm = (pr[o + ns - 1, 2] - pr[o, 2]) * level                                           # from the first shell piece to the last, metres across
        f = -air[i] * LUNGS_ * mass[i] * G * AHEAD * L[i] * level / arm                        # light: up in front, down behind
        out[o, 1] += f
        out[o + ns - 1, 1] -= f
        for e in range(o, o + per):
            worst = max(worst, abs(out[e, 0]), abs(out[e, 1]), abs(out[e, 2]))
    return worst


class Turtle:
    """`n` turtles in pieces[at]. Set the pose (`phase` in beats, `effort` (n, 2) left and right 0..1, `held`, `fold` (n, 2), `look` (n, 2) right and up,
    `rudder`), then `shape()`; the record that goes on the wire is `record(i)`, and the pose worked from is exactly what the shader makes of it."""

    def __init__(self, pieces: W.Pieces, at: slice, n=1, shell=1.0):
        self.p, self.at, self.n = pieces, at, n
        self.L = np.broadcast_to(np.asarray(shell, float), (n,)).copy()
        self.phase, self.held, self.rudder = np.zeros(n), np.zeros(n), np.zeros(n)
        self.effort, self.fold, self.look = np.ones((n, 2)), np.zeros((n, 2)), np.zeros((n, 2))
        self.was, self._new, self._placed = np.zeros((n * PER, 3)), np.zeros((4, n * PER, 3)), False
        L = self.L[:, None]
        ds, wide, tall = _DS[None] * L, _WIDE[None] * L, _TALL[None] * L
        k = {f: np.zeros((n, PER)) for f in W.Pieces.FIELDS}
        s = slice(0, len(SHELL))
        body = W.RHO * FULL * wide * tall * ds
        k["mu"][:, s] = body
        k["mn"][:, s] = W.RHO * np.pi / 4 * tall ** 2 * ds
        k["mb"][:, s] = ROUND * W.RHO * np.pi / 4 * wide ** 2 * ds
        k["kn"][:, s] = .5 * W.RHO * CROSS * tall * ds
        k["kb"][:, s] = .5 * W.RHO * CROSS * wide * ds
        front = np.pi / 4 * (wide * tall).max(1, keepdims=True)
        k["kt"][:, s] = .5 * W.RHO * BODY_DRAG * front * ds / ds.sum(1, keepdims=True)
        lost = lambda m: np.concatenate([np.maximum(m[:, :-1] - m[:, 1:], 0), m[:, -1:]], 1)
        k["sb"][:, s] = lost(ROUND * W.RHO * np.pi / 4 * wide ** 2)
        k["sn"][:, s] = lost(W.RHO * np.pi / 4 * tall ** 2)
        k["iroll"][:, s] = body * (wide ** 2 + tall ** 2) / 16 + W.RHO * np.pi / 128 * (wide ** 2 - tall ** 2) ** 2 * ds
        k["kroll"][:, s] = .5 * W.RHO * CROSS * wide ** 4 / 32 * ds
        h = len(SHELL)                                                      # the head and neck: .30 long, .12 high, .13 wide
        k["mu"][:, h] = W.RHO * .7 * .30 * .12 * .13 * self.L ** 3
        k["mn"][:, h] = W.RHO * np.pi / 4 * .12 ** 2 * .30 * self.L ** 3
        k["mb"][:, h] = W.RHO * np.pi / 4 * .13 ** 2 * .30 * self.L ** 3
        k["lb"][:, h] = .5 * W.RHO * 1.5 * .30 * .13 * self.L ** 2
        k["kn"][:, h] = .5 * W.RHO * PLATE * .30 * .12 * self.L ** 2
        k["kb"][:, h] = .5 * W.RHO * PLATE * .30 * .13 * self.L ** 2
        chord = (T.TRAIL(MID) - T.LEAD(MID))[None] * L                       # the front flippers
        span = np.diff(EDGES)[None] * L
        thick = T.THICK(MID)[None] * L
        self.ln0 = np.zeros((n, PER))
        self.ln0[:, h] = .5 * W.RHO * 1.5 * .30 * .12 * self.L ** 2          # the head turned aside: a small rudder (never stalled: its slope in cn_slope is 0)
        for side in (0, 1):
            f = slice(h + 1 + side * STRIPS, h + 1 + (side + 1) * STRIPS)
            k["mu"][:, f] = W.RHO * .7 * chord * thick * span
            k["mn"][:, f] = W.RHO * np.pi / 4 * chord ** 2 * span
            k["kn"][:, f] = .5 * W.RHO * PLATE * chord * span
            k["kt"][:, f] = .5 * W.RHO * SKIN * 2 * chord * span
            self.ln0[:, f] = .5 * W.RHO * SLOPE * chord * span
        g = h + 1 + 2 * STRIPS                                               # the hind flippers
        hw = 2 * np.interp(HIND_AT / T.HIND, [0, .2, .45, .7, .88, .97, 1], [.066, .066, .078, .092, .084, .052, .004])[None] * L
        hs = HIND_DS[None] * L
        for side in (0, 1):
            f = slice(g + side * len(HIND_AT), g + (side + 1) * len(HIND_AT))
            k["mu"][:, f] = W.RHO * .7 * hw * .03 * self.L[:, None] * hs
            k["mn"][:, f] = W.RHO * np.pi / 4 * hw ** 2 * hs
            k["kn"][:, f] = .5 * W.RHO * PLATE * hw * hs
            k["kt"][:, f] = .5 * W.RHO * SKIN * 2 * hw * hs
            self.ln0[:, f] = .5 * W.RHO * 2.2 * hw * hs                      # a short broad paddle
        k["ln"] += self.ln0
        for f in W.Pieces.FIELDS:
            getattr(pieces, f)[at] = k[f].ravel()
        self.mass = k["mu"].sum(1)
        self.plates = (self.ln0 > 0).ravel()
        self.attack = np.zeros(n * PER)                                      # each piece's angle to its own path, last step (for the checks)
        self._ln0, self._slope = np.ascontiguousarray(self.ln0.ravel()), self.cn_slope()
        # the few rest points whose drawn places give the head's and the hind flippers' frames
        e = .01
        hy = float(T.HY(.13))
        rest = [[0, hy, T.SNOUT + .13, 3], [0, hy, T.SNOUT + .13 + e, 3], [e, hy, T.SNOUT + .13, 3]]
        for side in (-1, 1):
            for l in HIND_AT:
                rest += [[side * .5, 0, l, 2], [side * .5, 0, l + e, 2], [side * (.5 + e), 0, l, 2]]
        self.rest = np.array(rest, float)
        self.shape()

    def record(self, i=0) -> dict:
        return T.record(float(self.phase[i]), self.effort[i].tolist(), float(self.held[i]), self.fold[i].tolist(), self.look[i].tolist(), float(self.rudder[i]), own=True)

    def shape(self, swim: W.Swim = None, who=None, dt=None):
        """Write this step's pieces. With `swim`: also stall the plates by how they met the water in the step just gone."""
        _shape(self.L, self.phase, self.held, self.rudder, self.effort, self.fold, self.look, *_K[:9], self._new)
        p, at, stall = self.p, self.at, swim is not None and self._placed
        _place(stall, swim.R if stall else _NONE3, swim.xi if stall else _NONE2, _who(who, self.n), float(dt or 1.0), self.was, self._new,
               p.r[at], p.t[at], p.n[at], p.b[at], p.ln[at], self._ln0, self._slope, self.attack, STALL)
        self._placed = True

    def cn_slope(self):
        s = np.zeros((self.n, PER))
        h = len(SHELL)
        s[:, h + 1:h + 1 + 2 * STRIPS] = SLOPE
        s[:, h + 1 + 2 * STRIPS:] = 2.2
        return s.ravel()


_NONE3, _NONE2 = np.zeros((1, 3, 3)), np.zeros((1, 6))


def _who(who, n):
    return np.arange(n) if who is None else np.ascontiguousarray(who, np.int64).reshape(-1)


def alone(shell=1.0):
    """One turtle by itself in open water: (pieces, body, swim, reflex)."""
    p = W.Pieces(np.zeros(PER, int))
    body = Turtle(p, slice(0, PER), 1, shell)
    w = W.Swim(p, [[0, 0, 0]], [np.eye(3)], sink=[0.0], righting=body.mass * W.G * METACENTRE * shell)
    return p, body, w, Reflex(body)


class Reflex:
    """What the turtle does with its body to get what it wants. In: `turn` (radians a second, positive to the right), `speed` (m/s), `climb` (radians,
    nose up), and four states a behaviour may ask for: `hang` (hold still in mid water), `settle` (lie on the bottom), `breathe` (at the surface:
    light, the head up and out), `fold` (n, 2) (a flipper laid back, as along the glass). Out: the pose on the wire and the air in its lungs (`swim.sink`).
    Each step: `sense(swim, who, dt)`, `act(dt)`, then `swim.step(dt, push=reflex.push(floor, surface))`.

    How each is done with the body:
    - speed: it beats, a whole beat at a time, at a rate that would carry it a little faster than it wants (`burst`), and when it is going
      faster than it wants it holds the flippers in the glide until it has slowed: beats and glides are the result, not a timetable.
    - turn: the outer flipper beats harder than the inner (thrust far from the middle turns it), the head looks into the turn and the front
      flippers follow the head (bigtank_turtle.TRIM: the inner one's leading edge down, the outer one's up), which rolls it into the turn and
      lets the flippers' lift pull it round; the hind flipper on the inside is swung out (a brake on that side). It steers by how fast it is
      really turning and by how it is sliding sideways, so going straight is held too; gliding, it takes a beat when the turn is off.
    - climb and dive: the head looks up or down; the hind flippers curl with it and the front flippers' leading edges turn with it: wings in
      front, an elevator behind. Pitch is held by the same reflex. Swimming, its lungs stay trimmed level: it climbs by its flippers (lighter
      lungs lift it bodily, and rising level like that pushes the flippers, which lie ahead of its weight, down: its nose goes the wrong way).
      It does not hold its depth by itself (a beat sinks it a centimetre or two a second): the behaviour asks for the climb that holds it.
    - hang, rise to breathe, settle: the air it holds, no beats. Hanging, a little more air when it is sinking and less when rising. At the
      surface light, which also brings its head up (the lungs lie ahead of the weight: `push`), with the head looking up and out. Settling,
      heavy, the flippers folded back; the sand holds it up (`push`). It leaves the sand by taking the weight off (settle off) and beating.
    """

    def __init__(self, body: Turtle, hertz=1 / T.BEAT, cruise=.46, slow=.85, quick=1.45, burst=1.2):
        self.b, self.hz0, self.u0 = body, hertz, cruise
        n = body.n
        self.turn, self.speed, self.climb = np.zeros(n), np.full(n, float(cruise)), np.zeros(n)
        self.hang, self.settle, self.breathe, self.fold = np.zeros(n, bool), np.zeros(n, bool), np.zeros(n, bool), np.zeros((n, 2))
        self.plunge = np.zeros(n, bool)
        self.beating, self.hz = np.zeros(n, bool), np.full(n, float(hertz))
        self.moves = np.zeros((4, n, 2))                                     # how fast the beat's rate, the folds, the hind feet's swing and the look are changing
        self.ease, self.swell = np.zeros(n), np.zeros((n, 2))                # how fast it is going into or out of the glide, and each stroke is growing
        self.u, self.air = np.zeros(n), np.zeros(n)
        self.calm, self.gaze, self.lift = np.zeros(n, bool), np.zeros((n, 2)), np.zeros(n)     # lying calm it looks about (`gaze`); `lift`: more air, -1..1
        self.nod = np.zeros(n)                                               # the steady look up or down it has found it needs to hold its angle
        self.room = np.ones(n)                                               # how much of a full stroke there is room for, 0..1
        self.fwd, self.rates, self.fresh = np.zeros((n, 3)), np.zeros((n, 3)), True
        self.now, self.pitch, self.roll, self.rise, self.path, self.side = (np.zeros(n) for _ in range(6))
        self.rx = np.array([hertz, slow, quick, burst, STRIDE, STEER, SLIP, LUNGS, W.G, LUNGS_AHEAD, EASE, SOFT, SOFT_AT, cruise, BREATH, HURRY, START, DAMP, LAID, HOLD, ACROSS, NEUTRAL, SWELL, KEEN, BANK, BANKED, ROLL, ROLL_DAMP, PULL, INNER, RUDDER, NOSE, FIRST, UPRIGHT, PLUNGE, PLUNGE_FROM, DOWNS, FRONT_DOWN, LEAD, QUICKEN, SWING, LOOKS, STILL], float)
        self.full, self.low, self.nose = np.zeros((len(body.p.owner), 3)), np.zeros(n), np.zeros(n)
        body.held[:], body.phase[:] = 1.0, T.GLIDE_AT                        # it starts in the glide
        body.shape()

    slow = property(lambda self: self.rx[1], lambda self, v: self.rx.__setitem__(1, v))         # the slowest and the quickest it beats, of its book beat
    quick = property(lambda self: self.rx[2], lambda self, v: self.rx.__setitem__(2, v))
    burst = property(lambda self: self.rx[3], lambda self, v: self.rx.__setitem__(3, v))

    def sense(self, swim: W.Swim, who, dt):
        """What it feels of its own going: where it points (evened over half a second), its speed along that now and over a beat (`u`), pitch
        and roll, its turning about its own axes (felt a little late: W.LAG), its rise, the slope it is really going along, its slide to the right."""
        self.swim, self.who = swim, _who(who, self.b.n)
        _sense(swim.R, swim.xi, self.who, dt, W.LAG, self.fresh, self.fwd, self.now, self.u, self.pitch, self.roll, self.rates, self.rise, self.path, self.side)
        self.fresh = False

    def act(self, dt):
        """Beats and glides (the beat's rate and size rise and fade together, HOLD; it beats when it is slower than it wants or not
        turning as it means to, and stops at a beat's end when it has its speed); the turn (the inner flipper eases, the hind flippers and the
        head go over, the front flippers' edges turn apart with the head); the climb (the head up or down, the flippers' edges and the hind
        flippers with it); the lungs (heavy to settle, light to breathe or to leave the sand; swimming it is trimmed level). Then the pieces."""
        b = self.b
        _act(dt, self.who, self.turn, self.speed, self.climb, self.hang, self.settle, self.breathe, self.plunge, self.fold, self.calm, self.gaze, self.lift, self.room,
             self.beating, self.ease, self.swell, self.hz[:, None], self.moves, self.air, self.nod, self.u, self.now, self.pitch, self.roll, self.rates, self.rise, self.path, self.side,
             b.phase, b.held, b.rudder[:, None], b.effort, b.fold, b.look, b.L, b.mass, self.swim.sink, _K[3], self.rx)
        b.shape(self.swim, self.who, dt)

    def push(self, floor=None, surface=None, glass=None):
        """What Swim.step(push=) must be given each step for these turtles: where the lungs' lift really acts (ahead of the weight: a couple that
        brings a light turtle's head up and a heavy one's down), and the sand's, the air's and the glass's push when they are given. The same
        array each call. `pressed`: the hardest of them, newtons; `low`: each turtle's lowest point; `nose`: how high its nostrils are."""
        b, w = self.b, self.swim
        self.pressed = _push(w.R, w.X, w.xi, self.who, b.p.r[b.at], b.p.t[b.at], b.p.b[b.at], b.p.mu[b.at], b.L, b.mass, self.air, float(floor or 0.0), float(surface or 0.0),
                             float(glass or 0.0), (floor is not None) + 2 * (surface is not None) + 4 * (glass is not None), _K[5], _K[9], self.rx,
                             self.full[b.at], self.low, self.nose)
        return self.full


# ------------------------------------------------------------------------------------------------------- in the tank

HABITS = {                                         # what one turtle is like: rates and likings, never a course or a time (measured by bigtank_turtle_life.py)
    "air_s": 230.0,                                # seconds its air lasts at an easy cruise: less when it works hard, about four times as long lying still
    "breath": (.26, .50),                          # it feels like going up when its air is down to somewhere between these: another figure each breath
    "sleepy": (.7, 1.3),                           # and lies down when it is this tired: another figure each rest
    "tired_s": 420.0, "rest_s": 75.0,              # seconds of easy cruising until it is tired, and of lying down until it is not
    "curious": (55.0, .62, 28.0),                  # its interest in the glass: a mood's memory (s), how far moods swing (at 1 it goes), s at the glass until it has seen enough
    "wander": (13.0, .085),                        # its wandering: the memory of a turn (s), how hard it turns (radians a second)
    "depth": (70.0, .1, .95),                      # the depth it feels like: memory (s), its liking (m; 0 is the middle of the TVs), how far that swings
    "pace": (40.0, .10),                           # how briskly it paddles: memory (s), the swing, of its cruise
}


def _outline():
    """A few hundred points that hold its furthest reaches: the shell's edge, the flippers' and the head."""
    P = T.shape(.16)["points"]
    return np.concatenate([P[P[:, 3] == k][::s] for k, s in ((0, 9), (1, 3), (2, 7), (3, 13))])


class SwimTurtle:
    """The tank's turtle. It follows nothing: it has air that runs down (faster when it works), a tiredness, a passing curiosity about the glass, a
    wandering turn and a depth it feels like, and it sees the glass, the sand, the surface and (`ahead`) everybody's way. Each step those
    become wants for its reflex (a turn rate, a climb, a speed); where it then is, is the water's answer (Water.step). Breathing, lying on the
    sand and nosing along the glass are what those states lead to; nothing outside says when or where."""

    in_water = has_wishes = True                   # has_wishes: the world's timetable leaves it alone (bigtank._urges)
    ahead = None                                   # the tank's shared look-ahead (bigtank_ahead.Ahead), when the world gives it one: it steers clear of everybody
    EASY = .22                                     # rad/s: the hardest it turns for what it has in mind; `hardest` is for getting clear of others
    hardest, steepest, lag = .5, .42, 1.5         # for it: the hardest it turns (radians a second), its steepest climb, seconds its body takes to answer a turn
    room = (-10.5, 10.5, -15.0)                    # its walls: left, right, back (metres; the glass is z = 0). The world may set it at any time; read afresh each step
    kind, heave = "turtle", 0.0
    berth = 1.2                                    # metres of water between skins at which it is told of another animal (nudge): it needs them to turn in
    CRUISE = .50                                   # m/s for a metre of shell: what the measured beat carries it at (STRIDE)
    PASS = 1.25                                    # shell lengths from the glass to its middle as it goes along it: a flipper's length and the water to turn in
    MIND = .25, .25, .30                           # seconds: how what it wants (turn, climb, speed) comes and goes: moved by an acceleration, never set
    SLOPES = .18, .20                              # it goes to another depth on a long easy slope: radians for each metre it is off, and the steepest
    RISE, CLEAR_OUT = .35, .015                    # it comes up at this angle until its nostrils are this far out (shell lengths)
    OPEN = 9.0                                     # shell lengths of open water it wants ahead before it goes up: the way up, the breath and the way down are nearly straight
    AFLOAT = .5                                    # how much of a stroke there is room for at the surface as it comes up to breathe
    STEADY = .15                                   # rad/s: the hardest it turns on the last of its way up (a leaning turtle cannot get its head out)
    UNDER = .8                                     # and as it goes down again
    PLUNGE_S = 3.5                                 # seconds of quick strokes with which it goes down, at the most: four beats ...
    DRIVEN = .65, -.12                             # ... or until it has this much way on (m/s, a metre of shell) with its nose this far down
    GASP = 1.8                                     # seconds of nostrils out that fill its lungs
    LOW, FULL = .24, .97                           # of its air: when it must go up whatever else it wants, when it has enough

    def __init__(self, pos, yaw, shell=1.0, floor=-1.665, surface=3.35, seed=1, habits=None):
        self.habits = HABITS | dict(habits or {})
        self.rng = np.random.default_rng([seed, 5])
        self.pos, self.yaw, self.shell, self.floor, self.surface = np.array(pos, float), float(yaw), float(shell), float(floor), float(surface)
        c, s = math.cos(self.yaw), math.sin(self.yaw)
        self.A = np.array([[c, 0.0, -s], [0.0, 1.0, 0.0], [s, 0.0, c]])
        self.air, self.tired, self.keen = float(self.rng.uniform(.4, 1)), float(self.rng.uniform(0, .8)), float(self.rng.normal(0, .5))
        self.low, self.weary = float(self.rng.uniform(*self.habits["breath"])), float(self.rng.uniform(*self.habits["sleepy"]))
        self.drift, self.mood, self.brisk = 0.0, float(self.rng.normal(0, .6)), 0.0
        self.do, self.stage, self.since, self.t, self.side = "cruise", 0, 0.0, 0.0, 1.0 if s >= 0 else -1.0
        self.speed, self.work, self.pitch, self.bank, self.w, self.climb, self.phase, self.gliding = .30, .5, 0.0, 0.0, 0.0, 0.0, 0.0, False
        self.out, self.nose, self.met, self.down, self.want, self.rec = False, -1e9, None, False, None, None      # `nose`: how high its nostrils are
        self.asks = [[0.0, 0.0], [0.0, 0.0], [.30, 0.0]]                    # the turn, the climb and the speed it is asking of its body now, and how fast each is changing
        self.way, self.clear, self.left = 0.0, False, 0.0                   # which way it is turning to find open water (OPEN), whether it has found it, how much of it is left
        self.urge, self.veer, self.half = np.zeros(3), 0.0, (.75 * self.shell, .28 * self.shell, .68 * self.shell)
        self.level, self.shift, self.back, self.ring, self.rank = float(self.pos[1]), 0.0, 0.0, 1.0, 3.0           # the world writes these on every animal; this one reads none

    # ------------------------------------------------------------------------------------------------ what the world asks of it

    @property
    def idle(self):                                # to the world it is always free to give way, except lying on the sand
        return "cruise" if self.do == "rest" else self.do

    @property
    def span(self):                                # across the flippers: what others keep clear of
        return 1.5 * self.shell

    bl = span

    @property
    def thick(self):
        return .45 * self.shell

    def tell(self, do, arg=None):
        """An event asked for by name: it only changes how the turtle feels. It is short of air, or tired, or curious; the rest is its own doing."""
        if do == "breathe":
            self.air = min(self.air, self.LOW - .01)
        elif do == "rest":
            self.tired, self.air = max(self.tired, 1.4), max(self.air, .6)
        elif do == "glass":
            self.keen = max(self.keen, 1.5)

    def busy(self) -> bool:
        return self.do != "cruise" or self.air < self.low or self.tired > self.weary or self.keen > 1

    def break_off(self) -> bool:
        self.keen = min(self.keen, 0.0)
        return self.do == "glass"

    def nudge(self, v):
        """The world's last resort (two skins too near): a wish to go that way, not a push."""
        self.urge = np.asarray(v, float)

    def bump(self, way, gap):
        """The nearest other skin: `gap` metres off, `way` pointing from it to this one. Inside BUMP the water between two bodies, and then the
        bodies themselves, press it away (Water.step): a force, as the glass is, and the same one the sharks feel."""
        self.met = (np.asarray(way, float), float(gap))

    def record(self) -> dict:
        return T.record(self.phase, (1.0, 1.0), 1.0, (0.0, 0.0), own=True) if self.rec is None else self.rec

    def body(self, P):
        r = self.record()
        return T.stroke(P, r["phase"], **T.posed(r)) * self.shell @ self.A.T + self.pos

    def hull(self):
        return self.body(OUTLINE)

    # ------------------------------------------------------------------------------------------------ how it feels

    def _feel(self, dt):
        """Its states run on: air and tiredness by what its flippers did, moods by chance with a memory."""
        h, n = self.habits, self.rng.standard_normal(4)
        lying = self.do == "rest" and self.down
        if self.nose > self.surface:
            self.air = min(self.air + dt / self.GASP, 1.0)
        else:
            self.air = max(self.air - dt * (.25 if lying else .4 + .6 * self.work) / h["air_s"], 0.0)
        self.tired = max(self.tired - dt / h["rest_s"], 0.0) if lying else min(self.tired + dt * (.4 + .6 * self.work) / h["tired_s"], 1.5)
        tau, sd = h["wander"]
        self.drift += -self.drift * dt / tau + sd * math.sqrt(2 * dt / tau) * float(n[0])
        tau, like, sd = h["depth"]
        self.mood += (like - self.mood) * dt / tau + sd * math.sqrt(2 * dt / tau) * float(n[1])
        tau, sd = h["pace"]
        self.brisk += -self.brisk * dt / tau + sd * math.sqrt(2 * dt / tau) * float(n[2])
        tau, sd, enough = h["curious"]
        if self.do != "glass":
            self.keen += -self.keen * dt / tau + sd * math.sqrt(2 * dt / tau) * float(n[3])
        elif self.pos[2] > -2.2 * self.shell:                               # at the glass: what it came to see grows stale
            self.keen -= dt / enough
        else:
            self.keen -= dt / (4 * enough)                                  # and it does not want to get there for ever

    def _next(self, do, stage=0):
        self.do, self.stage, self.since = do, stage, 0.0
        self.way, self.clear = 0.0, False

    def _choose(self):
        """What matters most to it now: air before everything, sleep before curiosity. The stages are where it has got to, by where its body is."""
        y, L = float(self.pos[1]), self.shell
        if self.do == "breathe":
            if self.stage == 0 and y > self.surface - .55 * L:
                self._next("breathe", 1)
            elif self.stage == 1:
                self.out = self.out or self.nose > self.surface + self.CLEAR_OUT * L
                if self.air > self.FULL:
                    self.out, self.low = False, float(self.rng.uniform(*self.habits["breath"]))
                    self.mood = min(self.mood, .5)                          # its lungs full, it goes down again
                    self._next("breathe", 2)
                elif self.out and self.nose < self.surface - .05:           # its head has gone under before it had enough: up once more
                    self.out = False
                elif not self.out and self.since > 7 and self.nose < self.surface - .1:     # it came up badly and lies there: down a little, and up again
                    self._next("breathe", 3)
            elif self.stage == 3 and y < self.surface - 1.1 * L:
                self._next("breathe", 0)
            elif self.stage == 2 and y < self.surface - 1.3 * L:
                self._next("cruise")
        elif self.do == "rest" and self.stage == 3:
            if y > self.floor + .8 * L:
                self._next("cruise")
        elif self.do == "rest":
            if self.air < self.LOW + .08 or self.stage == 2 and self.tired <= 0:
                self.weary = float(self.rng.uniform(*self.habits["sleepy"]))
                self._next("rest", 3)                                       # up off the sand
            elif self.stage == 0 and y < self.floor + .45 * L and self._ground(3.0, 1.1) <= self.floor:
                self._next("rest", 1)
            elif self.stage == 1 and self.down and self.speed < .05:
                self._next("rest", 2)
        elif self.air < self.LOW or self.air < self.low and self.do != "glass":
            self._next("breathe")
        elif self.tired > self.weary and self.air > .5:
            self._next("rest")
        elif self.do == "glass":
            if self.keen < 0:
                self._next("cruise")
        elif self.keen > 1:
            self._next("glass")

    # ------------------------------------------------------------------------------------------------ what it sees

    def _walls(self, x, z, yaw, curious):
        """How hard a wall of the room turns it now (0 not at all, 1 an easy turn, 1.8 all it has); `veer` says which way, and it keeps to that way
        until it is clear, so a corner does not catch it. Outside the room (it was made smaller) it heads for the middle, and swims back in."""
        L, (x0, x1, back) = self.shell, self.room
        if x < x0 or x > x1 or z < back:                                    # both from straight into the tank: the way between them never faces the glass
            off = math.atan2((x0 + x1) / 2 - x, z - back / 2) - ((yaw + math.pi) % (2 * math.pi) - math.pi)
            self.veer = 1.0 if off > 0 else -1.0
            return min(abs(off), 1.0)
        water, most, which = (-z, x1 - x, z - back, x - x0), 0.0, 0           # ahead of it when it heads pi, pi/2, 0, -pi/2
        for k in range(4):
            rel = yaw - math.pi * (1 - k / 2)
            toward = math.cos(rel)
            if toward > -.1:
                t = max(toward, 0.0)
                need = 2.0 * L * (1 - math.sqrt(max(1 - t * t, 0.0)))
                left = water[k] - (.9 if curious and k == 0 else 1.35) * L - 2.4 * self.speed * t      # its body answers two seconds late
                s = (1.5 * need + .3 - left) / (need + .3)
                if s > most:
                    most, which = s, k
        if most <= 0:
            self.veer = 0.0
        else:
            rel = (yaw - math.pi * (1 - which / 2) + math.pi) % (2 * math.pi) - math.pi
            right, left = water[(which - 1) % 4], water[(which + 1) % 4]    # the water it would turn into
            off = 1.0 if rel > 0 else -1.0                                  # on round, off the wall, the way it is already turned
            either = abs(rel) < .35 or abs(rel) < 1.1 and (right if rel > 0 else left) < 4 * L       # square on, or that way shut: the side with more water
            if self.veer == 0 or not either and self.veer != off:           # it keeps to its way while that still leads off the wall; turned the
                self.veer = (1.0 if right > left else -1.0) if either else off      # other way since (by others, a rock), it goes on round that way
        return min(most, 1.8)

    def _water(self, yaw) -> float:
        """How far the room goes on that way."""
        (x, _, z), (x0, x1, back), a, c = self.pos.tolist(), self.room, math.sin(yaw), -math.cos(yaw)
        far = ((x1 if a > 0 else x0) - x) / a if abs(a) > 1e-6 else 99.0
        return max(min(far, ((0.0 if c > 0 else back) - z) / c if abs(c) > 1e-6 else 99.0), 0.0)

    @staticmethod
    def _come(state, goal, ease, dt) -> float:
        """Towards `goal` as a mass on a well damped spring goes: `state` is [where it is, how fast it moves], `ease` the spring's time, seconds."""
        state[1] += ((goal - state[0]) / ease - 2 * state[1]) * dt / ease
        state[0] += state[1] * dt
        return state[0]

    def _ground(self, soon=1.5, wide=.8) -> float:
        """How high the bottom is, `wide` shell lengths about it, under it and where the next seconds take it: the sand, or the top of a rock (the look-ahead's boxes)."""
        r = getattr(self.ahead, "rocks", ())
        if not len(r):
            return self.floor
        (x, _, z), go, wide = self.pos.tolist(), soon * max(self.speed, 0.0), wide * self.shell
        xs, zs = sorted((x, x + go * math.sin(self.yaw))), sorted((z, z - go * math.cos(self.yaw)))
        under = r[(r[:, 0] < xs[1] + wide) & (r[:, 1] > xs[0] - wide) & (r[:, 4] < zs[1] + wide) & (r[:, 5] > zs[0] - wide)]
        return max(self.floor, float(under[:, 3].max())) if len(under) else self.floor

    # ------------------------------------------------------------------------------------------------ what it does about it

    def step(self, dt):
        self.t += dt
        self.since += dt
        self._feel(dt)
        self._choose()
        x, y, z = self.pos.tolist()
        L, do, stage, yaw = self.shell, self.do, self.stage, self.yaw
        still, top, rising = do == "rest" and stage in (1, 2), do == "breathe" and stage == 1, do == "rest" and stage == 3
        up, calm = top and self.out, do == "rest" and stage == 2
        ahead, across = math.cos(yaw), math.sin(yaw)                        # heading into the tank (+1) or at the glass (-1); to the right (+1) or the left
        if abs(across) > .35:
            self.side = 1.0 if across > 0 else -1.0
        turn, glide, speed = self.drift, None, self.CRUISE * L * (1 + self.brisk)                     # it wanders
        feels = min(max(self.mood, self.floor + .7 * L), self.surface - .9 * L)
        climb = min(max((feels - y) * self.SLOPES[0], -self.SLOPES[1]), self.SLOPES[1])
        if do == "glass":                                                   # to the glass on a slant and along it, the way it is going; near the tank's side it turns about
            x0, x1, _ = self.room
            if (x1 - x if self.side > 0 else x - x0) < 2.6 * L:
                self.side = -self.side
            closing = -1.5 * self.speed * ahead
            aim = self.side * (math.pi / 2 + min(max((-self.PASS * L - z) * .8 - closing, -.45), .75))
            off = (aim - yaw + math.pi) % (2 * math.pi) - math.pi
            if abs(off) > 1.9:                                              # about: by way of the open water, never nose to the glass
                off = -math.copysign(off, across)
            turn = .5 * off - .5 * self.w + .5 * self.drift
            speed *= .45 + .55 * min(max((-z - 2.0 * L) / (3.0 * L), 0.0), 1.0)      # it glides in and has a slow look
            climb = min(max((min(max(.5 * self.mood, -.5), .5) - y) * .25, -.15), .15)      # what there is to see is at the windows' height
        elif do == "breathe":
            climb, glide = (.33, False) if stage == 0 else (self.RISE, False) if stage == 1 else (-.36, False) if stage == 2 else (-.30, False)
            speed = max(speed, 1.1 * self.CRUISE * L)                       # it goes up for air with a will, whatever its mood
            if stage == 2 and self.speed > self.DRIVEN[0] * L and self.pitch < self.DRIVEN[1]:
                self.since = max(self.since, self.PLUNGE_S)
        elif do == "rest":
            climb, glide = (-.30, True if self.speed > .30 * L else None) if stage == 0 else (0.0, True) if still else (.30, False)
            if stage == 0 and (ground := self._ground(3.0, 1.2)) > self.floor:       # it lies on open sand: over a rock it swims on, and down beyond it
                climb, glide = min(max((ground + .8 * L - y) * .4, -.30), .30), None
        if do == "breathe" and stage == 0 and self.clear:                    # the open water it saw is used up as it goes: its heading wandered, and it is not ahead now
            self.left -= max(self.speed, 0.0) * math.cos(self.pitch) * dt
            if y < self.surface - 1.6 * L and self._water(yaw) < self.left:
                self.clear = False
        if do == "breathe" and stage == 0 and not self.clear and self.air > .10:
            x0, x1, back = self.room
            if self._water(yaw) > (need := min(self.OPEN * L, .55 * math.hypot(x1 - x0, back))):
                self.clear, self.left = True, need
            else:                                                           # to where there is open water ahead, and only then up
                self.way = self.way or (1.0 if self._water(yaw + 1.0) > self._water(yaw - 1.0) else -1.0)
                turn, climb = self.way * self.EASY, min(.3 * climb, .3 * (self.surface - 1.9 * L - y))
        turn = min(max(turn, -self.EASY), self.EASY)
        # without the look-ahead, another's skin very near: it turns away from it, before anything it had in mind
        ux, uy, uz = self.urge.tolist()
        if self.ahead is None and (ux or uy or uz):
            shy = min(max(.6 * (ux * float(self.A[0, 0]) + uy * float(self.A[1, 0]) + uz * float(self.A[2, 0])), -.6), .6)
            turn, climb = turn * (1 - abs(shy) / .6) + shy, climb + .25 * uy
        self.urge = np.zeros(3)
        # the walls, wherever they are just now: with no more water ahead than its turn needs, it turns along them
        s = self._walls(x, z, yaw, do == "glass")
        if s > 0:
            turn += min(s, 1.0) * (self.veer * .27 * max(s, 1.0) - turn)
            if do == "breathe" and stage == 0 and y < self.surface - 1.6 * L:       # it turns away first, and goes up with open water ahead
                climb *= 1 - min(1.5 * s, 1.0)
        # the sand and the air: no steeper down, or up, than the water left there allows
        soon = y + 1.5 * self.speed * math.sin(self.pitch)
        if do != "rest" or rising:
            climb = max(climb, -max((soon - self.floor - .45 * L) / (1.2 * L), -.15))
            if (ground := self._ground()) > self.floor:                      # over a rock with room for its down stroke
                climb = max(climb, min(max((ground + .8 * L - y) * .6, -.10), .36))
        if do != "breathe":
            climb = min(climb, max((self.surface - .55 * L - soon) / (1.2 * L), -.15))
        if do == "breathe" and y > self.surface - 1.6 * L and (stage < 2 or self.since < self.PLUNGE_S):
            most = .27 * min(s, 1.0)                                         # a wall close ahead comes first, the glass or the room's
            most = max(most, self.STEADY if stage < 2 else .04)
            turn = min(max(turn, -most), most)
        turn, climb = min(max(turn, -.62), .62), min(max(climb, -self.steepest), self.steepest)
        self.steering = turn, climb
        if self.ahead is not None and not still and not up:                 # everybody's way, eight seconds on: its own wish back when that is clear
            t, c = self.ahead.steer(self, turn, climb)
            turn = t
            if not (do == "breathe" and y > self.surface - 1.6 * L or do == "rest" and y < self.floor + 1.6 * L):       # it means to reach the air, or the sand
                climb = c
            self.steering = turn, climb
        tuck = min(max((1.05 * L + z) / (.4 * L), 0.0), .6)                 # squeezed close to the glass it draws its flippers in, both alike
        low = do != "rest" and y < self.floor + .5 * L and self.speed < .2 * L      # it has stopped by the sand and did not mean to
        turn, climb, speed = (self._come(s, goal, ease, dt) for s, goal, ease in zip(self.asks, (0.0 if calm else turn, climb, speed * (1.1 if glide is False else 0.0 if glide else 1.0)), self.MIND))
        self.want = {"turn": turn, "speed": speed,
                     "climb": climb, "fold": (.8, .8) if still else (tuck, tuck), "settle": still, "breathe": up, "plunge": do == "breathe" and stage == 2 and self.since < self.PLUNGE_S and s == 0, "calm": calm,
                     "gaze": (.35 * math.sin(self.t * .23), .06 + .05 * math.sin(self.t * .4)),
                     "lift": .5 if top or rising or low else 0.0,      # it leaves the sand by its lungs first, and floats up the last of the way to the air
                     "room": min(max((y - self.floor) / (.55 * L) - .33, (.1 if rising else 0.0) if do == "rest" else .3), max((self.surface - y) / (.5 * L) - .3, self.AFLOAT if top else self.UNDER if do == "breathe" else .2), 1.0)}


OUTLINE = _outline()


class Water:
    """All the tank's turtles on their own flippers, stepped together once a tick. The sand, the glass and the air are forces on the pieces that
    meet them (walls): the sand carries a turtle that lies on it, and what is lifted out of the water weighs what it weighs."""

    def __init__(self, turtles, tank, seed=0):
        self.turtles, n = list(turtles), len(turtles)
        self.p = W.Pieces(np.repeat(np.arange(n), PER))
        self.body = Turtle(self.p, slice(0, n * PER), n, [t.shell for t in self.turtles])
        self.swim = W.Swim(self.p, [t.pos for t in self.turtles], [t.A for t in self.turtles], sink=np.zeros(n),
                           righting=self.body.mass * W.G * METACENTRE * self.body.L)
        self.swim.start(np.array([-t.A[:, 2] * t.speed for t in self.turtles]))
        self.reflex, self.who = Reflex(self.body), np.arange(n)
        self.floor, self.surface, self.glass = tank["floor"], tank["surface"], -CLEAR
        self.rows = np.arange(n * PER).reshape(n, PER)
        self.pressed = 0.0                         # for the checks: the hardest any wall pressed last step, newtons
        self.flow = current(tank)

    def step(self, dt):
        m, sw, b = self.reflex, self.swim, self.body
        for j, t in enumerate(self.turtles):
            w = t.want
            if w is not None:
                m.turn[j], m.speed[j], m.climb[j], m.fold[j] = w["turn"], w["speed"], w["climb"], w["fold"]
                m.settle[j], m.breathe[j], m.plunge[j], m.calm[j], m.gaze[j], m.lift[j], m.room[j] = w["settle"], w["breathe"], w["plunge"], w["calm"], w["gaze"], w["lift"], w["room"]
        m.sense(sw, self.who, dt)
        m.act(dt)
        push = m.push(self.floor, self.surface, self.glass)
        self.pressed = m.pressed
        for j, t in enumerate(self.turtles):
            if t.met is not None and t.met[1] < BUMP:                       # another animal's skin very near: pressed away from it, the whole shell alike
                way, gap = t.met
                f = b.mass[j] * (WALL ** 2 * (BUMP - gap) - 2 * WALL * min(float(sw.xi[j, :3] @ way), 0.0))
                push[self.rows[j, :len(SHELL)]] += way * (f / len(SHELL))
            t.met = None
        sw.step(dt, water=self.flow, push=push)
        for j, t in enumerate(self.turtles):
            t.pos, t.A = sw.X[j].copy(), sw.R[j].copy()
            fwd = m.fwd[j]                         # where it is heading, the beat's nod evened out: what it steers by
            t.yaw, t.pitch, t.bank, t.w = math.atan2(fwd[0], -fwd[2]), float(m.pitch[j]), float(-m.roll[j]), float(-m.rates[j, 1])
            t.speed, t.climb, t.gliding = float(max(m.u[j], 0.0)), float(m.climb[j]), not bool(m.beating[j])
            t.phase, t.held, t.fold, t.effort, t.look = float(b.phase[j]), float(b.held[j]), b.fold[j].copy(), b.effort[j].copy(), b.look[j].copy()
            t.flat, t.rec, t.nose = float(b.fold[j].min() ** 1.5), b.record(j), float(m.nose[j])
            t.work = float((b.effort[j, 0] + b.effort[j, 1]) * .5 * m.hz[j] / m.hz0) if m.beating[j] else 0.0      # how hard it works: 1 is its easy beat
            t.down = bool(m.low[j] < self.floor + .004)            # its lowest point, as the sand last met it


SwimTurtle.Water = Water
