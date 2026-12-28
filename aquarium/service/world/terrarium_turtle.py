"""The terrarium's river turtles: bodies that move only by what their legs push on (water, wood, sand), and what each wants. From the motion stage
(aquarium/tools/terrarium_motion.py, which keeps the trace, the stick figures and the grey shape); used by aquarium/service/world/terrarium.py.

Nothing here sets where a turtle is or how fast it goes. A turtle is one stiff shell (a frame in aquarium/service/world/swim.py, imported, never
copied) with a head on a neck and four legs, in all six freedoms, and the same body and the same legs swim, walk, climb, slide and lie:
- In open water the spread foot is a plate dragged back through the water: swim.py's cross-flow drag on the foot's piece is the thrust, the
  folded foot coming forward costs little, and the sum moves and turns the shell. That is rowing, as freshwater turtles swim.
- A leg that can reach something solid feels for a hold (`_feel`): the place furthest ahead the way it wants to go, highest, best to stand on.
  It reaches there and takes hold (claws). From then on the foot stays where it is in the world, and the leg is a spring between that hold and
  where its programme has the foot by now: the programme draws the foot back along the shell and down under the hip, and the spring takes the
  shell forward and up. A leg is only so strong (`STRONG`), a muscle under load shortens slowly (Hill's curve, `_hill`), and a hold only bears
  what claws and friction bear (`HOOK`, `GRIP`, `PULL_OFF`). So it hangs, heaves, slips and stalls as a heavy thing does.
- Above the waterline nothing holds the turtle up: every piece that is out of the water weighs what it weighs (swim.py takes a body as weightless
  in water; the lost buoyancy is added here, piece by piece, through `push`, and what is out of the water is given no water to move). The
  shell's underside and rim rest and scrape on whatever they meet: springy contact with real sticking friction. So the shell tips over an edge
  as one piece when its weight passes the edge, slides in when it hangs over the water, and lies still when the legs stop.
- Effort is paid for: the legs' pull, as a share of its weight, runs up a debt; at its limit the turtle stops and holds, and goes on when it has
  its breath back (a pause drawn afresh each time). Heaves and rests are the result of that, not a timetable.
- Another turtle's shell is one more solid thing to stand on, lean on and slide off; it is pushed as hard the other way.
- One that lies at rest (legs slack, less than a millimetre a second for half a second) is not worked out again until it wants something or is
  pushed: nothing acts on it that is not balanced.

Its urges (`Mind`, 20 times a second; the numbers are the scene file's): it cools in the water and warms under the lamp, and each has its own limit,
drawn afresh: so it hauls out, and goes back in. One that sees another climbing out near it cools of the idea of swimming sooner (they follow each
other). In the water it swims from place to place, comes up for breath, lies a while on the bottom. A climb that comes to nothing tires it: it swims off
and tries later. A fright sends it into the water at once. No turtle knows where the glass is except by touching it.

What swim.py does not cover and this file adds through `push` and by rewriting the pieces' water numbers each step: pieces out of the water, contact
with solids, legs that hold. The step (`_live`) is one compiled loop, 480 times a second.

Frames: each enclosure's own (terrarium_set.py): x to the viewer's right from the middle of its pane, y up from the pane's middle, the glass
at z = 0 and the enclosure behind it (z < 0). A body's axes are swim.py's: the columns of R are right, up, tail; the nose looks along -z.
Sizes are in shell lengths (the carapace, 0.36 m for a grown yellow-spotted river turtle) unless they say metres.
"""
from __future__ import annotations

import numpy as np

from aquarium.service.world import solids as SO
from aquarium.service.world import swim as W

fast = SO.fast_for(__file__)
RHO = 1000.0                                   # fresh water
# -- the shell, from the photographs (side: 1, 2; above: 9, 10; below: 11): a low dome, widest behind the middle, a flat plastron
WIDE, RIM_Y, DOME, FLOOR_Y = .76, -.045, .27, -.135        # width; the rim's height; the dome above the rim; the plastron
STA = np.array([-.38, -.19, 0.0, .19, .38])                # where the shell is cut, along its length (nose at -0.5)
STA_DS = .20
STA_WIDE = np.array([.50, .70, .76, .74, .52])
STA_TALL = np.array([.21, .33, .37, .34, .22])
STA_MID = FLOOR_Y + STA_TALL / 2
FULL = .52                                     # how much of its box a station's flesh and bone fill (a 0.36 m turtle: about 4.8 kg)
CROSS, BLUNT, ROUND = 1.0, .32, .60            # cross-flow drag; drag along itself on the frontal area (a blunt shell with limbs: GUESS); as the big tank's turtle
METACENTRE = .050                              # shell lengths: buoyancy above weight (lungs under the dome, heavy plastron below: GUESS)
ROLL_DRAG = 5.0                                # a wide flat rim with four limbs out resists rolling far more than a round body of its width (GUESS)
CALM = .25                                     # 1/s: slow water's own friction on a shell that rocks or bobs at the surface (keeps a floating body from rocking for ever)
FLOAT = .035                                   # lungs full: buoyancy over weight (it floats with the top of the shell awash)
# -- head and neck (photograph 2: the neck stretched is a third of the shell, the head a sixth)
NECK_AT = np.array([0.0, -.035, -.46])
NECK, HEAD = .20, .18
# -- legs: front left, front right, hind left, hind right
SIDE = np.array([-1.0, 1.0, -1.0, 1.0])
HIP = np.array([[-.27, -.075, -.31], [.27, -.075, -.31], [-.25, -.075, .33], [.25, -.075, .33]])
LEG = np.array([.27, .27, .30, .30])                      # a leg's reach from HIP to the wrist or ankle (v2, 27 Dec: the bones below, from ROOT, less the little way ROOT lies inside HIP)
BONE = np.array([[.170, .145], [.170, .145], [.190, .160], [.190, .160]])     # v2 (27 Dec): upper arm and forearm; thigh and shank, shell lengths. From the albino slider swimming
                                                          # (wVoaepcY0iE) and the slider walking onto its platform (iJ6XFNv29n4): a stretched arm reaches about half a shell
                                                          # past its shoulder with the hand; the old legs were .22 + .22 bones and a hand of .078: hoses with small feet
REC_HIP = np.array([[-.27, -.075, -.31], [.27, -.075, -.31], [-.25, -.075, .33], [.25, -.075, .33]])     # the record's own frame for the ankles (terrarium.py's header):
REC_LEG = np.array([.36, .36, .40, .40])                                                                 # unchanged, so that the message is what it was
FOOT_AREA = np.array([.030, .030, .046, .046])            # shell lengths squared: the spread foot and the lower leg behind it (hind feet are the big paddles; v2: the real, bigger hands and feet)
AZ0 = np.radians([28.0, 28.0, 78.0, 78.0])                # rowing: the foot's place round the hip, seen from above: 0 is straight ahead, 90 straight out
AZ1 = np.radians([128.0, 128.0, 166.0, 166.0])
EL_DOWN, EL_LIFT = np.radians(-14.0), np.radians(26.0)    # the sweep runs this far below level; the foot's arc on its way forward
STROKE, DUTY = 1.0, .45                                   # strokes a second at full effort; the share of a cycle that is the stroke back
LAID = .12                                                # a lying turtle's leg lets go once it bears less than this share of its weight (or the shell lies on three points)
GLIDE, PACE = .10, .35                                    # stroke and glide (mend, 25 Dec): a stroke is made at its own speed, and less effort is a longer glide
                                                          # between strokes, legs held back, not a slower sweep (which pushed on the water too slowly to
                                                          # drive the shell: 4 cm/s at a cruise's effort, a treadmill). GLIDE: the clock's share where the legs
                                                          # hold, swept back; under PACE of effort the stroke itself slows too, to nothing at none
ROW_F = np.array([.88, .88, .20, .20])                    # on a hold: a foot's furthest reach ahead of its hip, leg lengths
ROW_R = np.array([-.62, -.62, -.97, -.97])                # and behind it at the end of the stroke
STANCE = .40                                              # shell lengths: how far out from the middle line a foot stands
UNDER = (.34, .46)                                        # shell lengths: the plan under the plastron (half wide, half long), where no foot takes or keeps a hold
STAND_AT = .115                                           # the hip above the foot's hold when it walks (the plastron hangs .06 under the hip). v2 (27 Dec): it carries its shell a thumb clear of the ground, forearms upright under sideways upper arms (iJ6XFNv29n4); was .07, the belly all but dragged
TIPS, BRACE = .22, .35                                    # radians a second: going over an edge faster than this it holds back with the legs that are still behind the edge; how much faster until they
                                                          # do nothing else (the film's big one takes 4 s over the lip, held on the edge)
HIGH = .05                                                # how much higher it stands to turn on the spot on open ground: with its belly down its claws only rake the sand
RAISE, LOWER = .12, .05                                   # metres a second: how fast a leg lifts the shell on its hold, unloaded, and how fast it lets it down (the film's
                                                          # tips over the lip in 4 s, let down on its front legs; at .12 it fell over in one)
STRONG = np.array([1.2, 1.2, 1.5, 1.5])                   # a leg's greatest pull, as a share of the turtle's weight (GUESS: it can hang on its front two)
SPRING, DAMP = 30.0, 1.6                                  # a holding leg: weights per metre of stretch, weights per m/s
TENSE = .35                                               # seconds for a leg to come to its full pull on a new hold (turtle muscle is slow)
HOOK = np.array([.60, .60, .45, .45])                     # what claws hold along the surface with no weight on them, as a share of weight (wood, rock)
GRIP = 1.0                                                # a clawed foot's friction on what it stands on
PULL_OFF = np.array([.30, .30, .15, .15])                 # how hard claws hold against being lifted straight off wood or rock, as a share of weight (GUESS: a climbing turtle hangs by one hand)
STEEP = .60                                               # tilted further than this (the cosine), it lifts a hand only while the other hand and a hind foot hold: with .15 and without this it
                                                          # went over backwards off the log about once in three minutes
FEEL_UP, FEEL_TOP = .5, .10                               # what a hold is worth for being high, for being level on top (against a metre further ahead)
V_REACH, V_HOLD = .40, .18                                # m/s: a free foot going to a hold; a leg drawing its hold back under no load (loaded: 3 to 5 cm/s walking, 1 hauling)
TURN_RATE = .8                                            # radians a second: turning on its feet under no load
REARS = np.radians(42.0)                                  # nose up past this, it leans forward over what it climbs
BACKS = 3.0                                               # how soon past REARS (x .45 radians) its hind legs stop heaving while no hand holds: by 51 degrees
LONE = 3.0                                                # seconds a foot keeps a hold that its partner across never joins
STALL = 2.5                                               # seconds a leg pulls with all it has and gets nowhere before it tries another hold
# -- contact of the shell with what it lies on
RUB = {"sand": .55, "wood": .40, "rock": .45, "glass": .12}        # friction of wet shell
GIVE = .004                                               # metres a point sinks in under a third of the turtle's weight


KICK = .45                                     # on its edge and stuck: how hard a leg shoves the rim off what it lies against (weights): GUESS
CROSS_SLOPE = .55                               # the steepest a way out of the water may lean across: tan 29 degrees (v2: GUESS)
TRY_SIDE = (6.0, 1e-3)                          # on its back, seconds it thrusts to one side before it tries the other (v2: GUESS)
RIGHTS = (.38, -.15, .90, 2.8)                 # on its back: where the head is set down (to the side, forward), how far down it reaches, how hard it thrusts (weights): GUESS


def _contacts():
    """The points of the shell that can touch something: the plastron's middle line and edges, the rim, the sides, the top."""
    pts = [(0, FLOOR_Y, z) for z in (-.36, -.12, .12, .36)]
    pts += [(s * .24, FLOOR_Y + .012, z) for s in (-1, 1) for z in (-.30, -.10, .10, .30)]
    pts += [(0, RIM_Y, -.50), (0, RIM_Y, .50)] + [(s * .21, RIM_Y, z) for s in (-1, 1) for z in (-.43, .43)]
    pts += [(-.38, RIM_Y, .04), (.38, RIM_Y, .04), (0, RIM_Y + DOME, .02)]
    return np.array(pts, float)


TOUCH = _contacts()



# ---------------------------------------------------------------------------------------------------------------- the compiled step

N_STA, HEAD_AT, FEET, CON = len(STA), len(STA), len(STA) + 1, len(STA) + 5
PER = CON + 3                                             # three more pieces that weigh nothing: what touches the shell is one push and one couple on them
HAND = np.array([[0.0, 0, 0], [1.0, 0, 0], [0, 0, 1.0]])  # where those are, shell lengths
ROW, REACH, HOLD = 0, 1, 2
# -- a foot as it is drawn (terrarium_turtle.pose in aquarium/tools builds the skin from this), shell lengths: ankle to toes, ankle to ball, the ankle over what it stands on
FOOT_LONG, FOOT_BALL, FOOT_HIGH = np.array([.125, .125, .160, .160]), np.array([.062, .062, .080, .080]), np.array([.026, .026, .032, .032])     # v2: wrist to the web's edge; to the ball; the wrist over the ground
ROOT = HIP + np.stack([-SIDE * .05, 0 * SIDE, np.array([.03, .03, -.03, -.03])], 1)          # the shoulder and the hip joint, just inside the shell's opening (v2; was .11 in)
ARM_REACH = .97 * BONE.sum(1)                                 # the furthest a wrist or ankle is drawn from ROOT: the bones straight, less a little
RUBS = np.array([RUB["sand"], RUB["wood"], RUB["rock"], RUB["glass"]])


@fast
def _solid(x, y, z, geo, hard, me, sC, sR, sRot, sroom, but=-1):
    """What a point is in, or how far from it: (depth, way out x 3, kind: 0 sand 1 wood 2 rock 3 glass or wall 4 another turtle's shell, whose, which one).
    `but`: leave out this one (to ask what else a point is in)."""
    H, u0, d0, cell, capA, capB, capR, rockC, rockR, rockRot, box = geo
    nd, nu = H.shape
    gu, gd = min(max((x - u0) / cell, 1.0), nu - 3.0), min(max((-z - d0) / cell, 1.0), nd - 3.0)
    j, k = int(gu), int(gd)
    fu, fd = gu - j, gd - k
    h = (H[k, j] * (1 - fu) + H[k, j + 1] * fu) * (1 - fd) + (H[k + 1, j] * (1 - fu) + H[k + 1, j + 1] * fu) * fd
    hx = ((H[k, j + 1] - H[k, j]) * (1 - fd) + (H[k + 1, j + 1] - H[k + 1, j]) * fd) / cell
    hd = ((H[k + 1, j] - H[k, j]) * (1 - fu) + (H[k + 1, j + 1] - H[k, j + 1]) * fu) / cell              # per metre behind the glass: -z
    ny = 1 / np.sqrt(hx * hx + 1 + hd * hd)
    best, bx, by, bz, bk, bo, bc = (h - y) * ny, -hx * ny, ny, hd * ny, 0, -1, 0
    if but == 0:
        best, bc = -9.0, -1
    for c in range(len(capR)):
        ax, ay, az = capA[c, 0], capA[c, 1], capA[c, 2]
        ex, ey, ez = capB[c, 0] - ax, capB[c, 1] - ay, capB[c, 2] - az
        qx, qy, qz = x - ax, y - ay, z - az
        t = min(max((qx * ex + qy * ey + qz * ez) / (ex * ex + ey * ey + ez * ez), 0.0), 1.0)
        ox, oy, oz = qx - t * ex, qy - t * ey, qz - t * ez
        dist = max(np.sqrt(ox * ox + oy * oy + oz * oz), 1e-9)
        if capR[c] - dist > best and but != 100 + c:
            best, bx, by, bz, bk, bo, bc = capR[c] - dist, ox / dist, oy / dist, oz / dist, 1, -1, 100 + c
    for w in range(2):                                             # the rocks, then the other turtles' shells
        C, A, Q = (rockC, rockR, rockRot) if w == 0 else (sC, sR, sRot)
        for c in range(len(C)):
            if w == 1 and (c == me or sroom[c] != sroom[me]):
                continue
            qx, qy, qz = x - C[c, 0], y - C[c, 1], z - C[c, 2]
            lx = qx * Q[c, 0, 0] + qy * Q[c, 1, 0] + qz * Q[c, 2, 0]
            ly = qx * Q[c, 0, 1] + qy * Q[c, 1, 1] + qz * Q[c, 2, 1]
            lz = qx * Q[c, 0, 2] + qy * Q[c, 1, 2] + qz * Q[c, 2, 2]
            rx, ry, rz = A[c, 0], A[c, 1], A[c, 2]
            k0 = max(np.sqrt((lx / rx) ** 2 + (ly / ry) ** 2 + (lz / rz) ** 2), 1e-6)
            gx, gy, gz = lx / rx ** 2, ly / ry ** 2, lz / rz ** 2
            k1 = max(np.sqrt(gx * gx + gy * gy + gz * gz), 1e-9)
            d = -k0 * (k0 - 1) / k1
            if d > best and but != 200 + 100 * w + c:
                gx, gy, gz = gx / k1, gy / k1, gz / k1
                best, bk, bo, bc = d, 2 + 2 * w, c if w == 1 else -1, 200 + 100 * w + c
                bx = Q[c, 0, 0] * gx + Q[c, 0, 1] * gy + Q[c, 0, 2] * gz
                by = Q[c, 1, 0] * gx + Q[c, 1, 1] * gy + Q[c, 1, 2] * gz
                bz = Q[c, 2, 0] * gx + Q[c, 2, 1] * gy + Q[c, 2, 2] * gz
    if hard:
        if z > best and but != 400:                                # the glass
            best, bx, by, bz, bk, bo, bc = z, 0.0, 0.0, -1.0, 3, -1, 400
        if -box[0] - z > best and but != 401:
            best, bx, by, bz, bk, bo, bc = -box[0] - z, 0.0, 0.0, 1.0, 3, -1, 401
        if box[1] - x > best and but != 402:
            best, bx, by, bz, bk, bo, bc = box[1] - x, 1.0, 0.0, 0.0, 3, -1, 402
        if x - box[2] > best and but != 403:
            best, bx, by, bz, bk, bo, bc = x - box[2], -1.0, 0.0, 0.0, 3, -1, 403
    return best, bx, by, bz, bk, bo, bc


@fast
def _points(P, geo, hard, depth, way, kind):
    """`_solid` for many points, no turtles (Pool.touch)."""
    none, rot, room = np.zeros((0, 3)), np.zeros((0, 3, 3)), np.zeros(1, np.int64)
    for i in range(len(P)):
        depth[i], way[i, 0], way[i, 1], way[i, 2], kind[i], _, _ = _solid(P[i, 0], P[i, 1], P[i, 2], geo, hard, -1, none, none, rot, room)


@fast
def _hill(load):
    """How fast a muscle shortens under a load (a share of the most it can hold), as a share of its unloaded speed (Hill 1938)."""
    load = min(max(load, 0.0), 1.0)
    return (1 - load) / (1 + load / .25)


@fast
def _feel(X, R, L, j, turn, up, down, to, geo, me, sC, sR, sRot, sroom, K, out):
    """Where leg j could take a hold now: it feels along rays from its hip, over and under and to the side, and of the places a leg reaches takes
    the one furthest ahead the way it wants to go, highest, and best to stand on. Fills `out` (point, way out, kind, whose); -> found."""
    side, leg = SIDE[j], LEG[j] * L
    hx, hy, hz = HIP[j, 0] * L, HIP[j, 1] * L, HIP[j, 2] * L
    Hx = X[0] + R[0, 0] * hx + R[0, 1] * hy + R[0, 2] * hz
    Hy = X[1] + R[1, 0] * hx + R[1, 1] * hy + R[1, 2] * hz
    Hz = X[2] + R[2, 0] * hx + R[2, 1] * hy + R[2, 2] * hz
    if _solid(Hx, Hy, Hz, geo, False, me, sC, sR, sRot, sroom)[0] < -1.05 * leg:      # nothing anywhere within its reach
        return False
    ca, sa = np.cos(.45 * turn), np.sin(.45 * turn)                # the way it wants to go, in its own frame, and a little to the side it turns to
    wx, wy, wz = to[0] * ca - to[2] * sa, to[1], to[2] * ca + to[0] * sa
    lo, hi, n = (-115.0, 80.0, 25) if j < 2 else (-172.0, -50.0, 19)
    back = (ROW_R[j] + .40 * (ROW_F[j] - ROW_R[j])) * leg
    best = -9.0
    for s in range(6):                                             # in under the shell, straight ahead, out to the side
        sp = side * (-.9, -.4, .05, .40, .85, 1.5)[s]
        for q in range(n):
            th = np.radians(lo + (hi - lo) * q / (n - 1))
            bx, by, bz = sp, np.sin(th), -np.cos(th)
            m = np.sqrt(bx * bx + by * by + bz * bz)
            bx, by, bz = bx / m, by / m, bz / m
            dx = R[0, 0] * bx + R[0, 1] * by + R[0, 2] * bz
            dy = R[1, 0] * bx + R[1, 1] * by + R[1, 2] * bz
            dz = R[2, 0] * bx + R[2, 1] * by + R[2, 2] * bz
            r = .08 * leg
            hit = False
            if _solid(Hx + dx * r, Hy + dy * r, Hz + dz * r, geo, False, me, sC, sR, sRot, sroom)[0] > -.002:
                continue
            for _ in range(9):
                d, nx, ny, nz, k, o, _ = _solid(Hx + dx * r, Hy + dy * r, Hz + dz * r, geo, False, me, sC, sR, sRot, sroom)
                if d > -.002:
                    hit = True
                    break
                r += max(-d, .002)
                if r > .98 * leg:
                    break
            if not hit or r < .20 * leg or nx * dx + ny * dy + nz * dz > -.12:                # (a grazing touch is no hold)
                continue
            ahead = (bx * wx + by * wy + bz * wz) * r
            if ahead < back:
                continue
            ux_, uz_ = (hx + bx * r) / L, (hz + bz * r) / L               # under its own shell is no hold: the plastron lies there (mend, 25 Dec: a hold under the
            if (ux_ / UNDER[0]) ** 2 + (uz_ / UNDER[1]) ** 2 < 1.0:       # chest drew the leg 79 to 95 % inside the shell)
                continue
            lat = hx + bx * r - side * STANCE * L
            score = ahead + (K[0] * (1 - 1.7 * down) + 1.5 * up * (1 - down)) * dy * r + K[1] * ny * L - .4 * abs(lat) + (0.0 if k != 4 else -.03)
            if score > best:
                best = score
                out[0], out[1], out[2] = Hx + dx * r + nx * d, Hy + dy * r + ny * d, Hz + dz * r + nz * d
                out[3], out[4], out[5], out[6], out[7] = nx, ny, nz, k, o
    return best > -9.0


@fast
def _push_at(wr, i, X, x, y, z, fx, fy, fz):
    """A push on body i at a place in the world: its share of the body's one push and one couple."""
    rx, ry, rz = x - X[i, 0], y - X[i, 1], z - X[i, 2]
    wr[i, 0] += fx; wr[i, 1] += fy; wr[i, 2] += fz
    wr[i, 3] += ry * fz - rz * fy; wr[i, 4] += rz * fx - rx * fz; wr[i, 5] += rx * fy - ry * fx


@fast
def _rides(o, X, xi, x, y, z):
    """How fast another turtle's shell moves at a place on it. What touches it is held, rubbed and damped against that, not against the world: against the
    world, two that touched while moving gave each other speed (24 Dec: up to 11 m/s)."""
    rx, ry, rz = x - X[o, 0], y - X[o, 1], z - X[o, 2]
    return xi[o, 0] + xi[o, 4] * rz - xi[o, 5] * ry, xi[o, 1] + xi[o, 5] * rx - xi[o, 3] * rz, xi[o, 2] + xi[o, 3] * ry - xi[o, 4] * rx


@fast
def _live(awake, dt, t, wl, X, R, xi, L, Wt, sroom, geos, K,
          go, turn, side, tilt, lie, down, loose, look, out,       # what the mind asks: effort, turn, step aside, pitch when rowing, lying down, for the water, let go, head, neck
          state, ph, q, spread, az, a, H, nH, on, who, ru, q0, tense, load, slip, stall, done, feelin,       # the legs
          anchor, has, under, effort, grounded, pull, alone, why, wall, going, rock,
          base, pr, pt, pn, pb, mn, mb, kn, kb, kt, sn, sb, kroll, iroll, roll_body, roll_water, wets, push,
          met, deepest, shoved):
    """One step of every turtle's shape and of every force on it that is not the water's (which swim.py works out from the pieces)."""
    N = len(L)
    sC, sR, sRot = np.empty((N, 3)), np.empty((N, 3)), np.empty((N, 3, 3))
    found = np.empty(8)
    push[:] = 0.0
    wr = np.zeros((N, 6))
    for i in range(N):
        for c in range(3):
            sC[i, c] = X[i, c] + R[i, c, 1] * .045 * L[i]
            for d in range(3):
                sRot[i, c, d] = R[i, c, d]
        sR[i, 0], sR[i, 1], sR[i, 2] = .38 * L[i], .18 * L[i], .50 * L[i]
    for i in range(N):
        if not awake[i]:                                          # it lies at rest: nothing it does or feels has changed
            continue
        geo, Li, W_, Ri = geos[0] if sroom[i] == 0 else geos[1], L[i], Wt[i], R[i]
        e0 = i * PER
        vx, vy, vz, ox, oy, oz = xi[i, 0], xi[i, 1], xi[i, 2], xi[i, 3], xi[i, 4], xi[i, 5]
        nheld = 0
        for j in range(4):
            nheld += state[i, j] == HOLD
        afloat = under[i] > .6 and nheld < 2
        feelin[i] -= dt
        feeling = feelin[i] <= 0
        if feeling:
            feelin[i] = .05 if nheld or under[i] < .9 else .12
        # the way it wants to go: ahead along the shell; where its front is stopped by something, along that thing instead, upward
        rear = min(max((np.arcsin(min(max(-Ri[1, 2], -1.0), 1.0)) - REARS) / .45, 0.0), 1.0)         # rearing up past this, it leans over what it climbs
        m = max(np.sqrt(Ri[0, 2] ** 2 + Ri[2, 2] ** 2), .2)
        gx, gy, gz = -Ri[0, 2] + side[i] * Ri[0, 0] - rear * Ri[0, 2] / m, -Ri[1, 2] + side[i] * Ri[1, 0], -Ri[2, 2] + side[i] * Ri[2, 0] - rear * Ri[2, 2] / m
        if loose[i] < -.5:                                        # backing out of where it is stuck
            gx, gy, gz = Ri[0, 2], Ri[1, 2], Ri[2, 2]
        m = np.sqrt(gx * gx + gy * gy + gz * gz)
        gx, gy, gz = gx / m, gy / m, gz / m
        m = np.sqrt(wall[i, 0] ** 2 + wall[i, 1] ** 2 + wall[i, 2] ** 2)
        stopped = min(m / .15, 1.0)
        px, py, pz = 0.0, 0.0, 0.0
        if m > .01:
            nx, ny, nz = wall[i, 0] / m, wall[i, 1] / m, wall[i, 2] / m
            px, py, pz = Ri[0, 0] * nx + Ri[1, 0] * ny + Ri[2, 0] * nz, Ri[0, 1] * nx + Ri[1, 1] * ny + Ri[2, 1] * nz, Ri[0, 2] * nx + Ri[1, 2] * ny + Ri[2, 2] * nz
            c = min(gx * nx + gy * ny + gz * nz, 0.0) * stopped
            over = .7 * (1 - 1.4 * down[i])                           # over what stops it; making for the water, down past it instead
            gx, gy, gz = gx - c * nx - over * c * -ny * nx, gy - c * ny - over * c * (1 - ny * ny), gz - c * nz - over * c * -ny * nz
            m = max(np.sqrt(gx * gx + gy * gy + gz * gz), .3)
            gx, gy, gz = gx / m, gy / m, gz / m
        for c in range(3):
            going[i, c] = Ri[0, c] * gx + Ri[1, c] * gy + Ri[2, c] * gz            # in its own frame
        upset = (Ri[1, 1] < .20 and under[i] < .7) or Ri[1, 1] < -.30     # on its back or past its edge: a leg has nothing it can hold on by, and would only hold it down there
                                                                  # (in the water too: on its back there it held the log upside down for 15 s, Run 5)
        brace = min(max((-(ox * Ri[0, 0] + oy * Ri[1, 0] + oz * Ri[2, 0]) - TIPS) / BRACE, 0.0), 1.0) if (Ri[1, 2] < -.12 and under[i] < .8 and lie[i] < .5) else 0.0       # its nose comes down over the edge: how hard it holds back
        eff = 0.0
        for j in range(4):
            leg, s_ = LEG[j] * Li, SIDE[j]
            hx, hy, hz = HIP[j, 0] * Li, HIP[j, 1] * Li, HIP[j, 2] * Li
            p = j ^ 1
            f0 = 1.0 if j < 2 else -1.0
            if state[i, j] == ROW:
                # in water one programme: sweep back spread, come forward folded. Turning, the legs on the inside do less, or row backwards.
                inner = turn[i] * s_ > 0
                amp = 1 - .75 * abs(turn[i]) if inner else 1.0
                backing = min(max((abs(turn[i]) - .3) / .4, 0.0), 1.0) if (inner and afloat) else 0.0
                if backing > .3:
                    amp = .9
                pace = min(go[i] / PACE, 1.0)
                rate = STROKE * pace
                if DUTY <= ph[i, j] < DUTY + GLIDE and go[i] > 1e-3:   # the glide: as long as it takes to make the cycle's time what the effort asks
                    rate = GLIDE / max(1.0 / (STROKE * go[i]) - (1 - GLIDE) / (STROKE * pace), GLIDE / (STROKE * pace))
                ph[i, j] = (ph[i, j] + rate * dt) % 1.0
                if ph[i, j] < DUTY:
                    u = ph[i, j] / DUTY
                    g, arc = (1 - np.cos(np.pi * u)) / 2, 0.0
                elif ph[i, j] < DUTY + GLIDE:
                    g, arc = 1.0, 0.0
                else:
                    u = (ph[i, j] - DUTY - GLIDE) / (1 - DUTY - GLIDE)
                    g, arc = 1 - (1 - np.cos(np.pi * u)) / 2, np.sin(np.pi * u)
                fold = min(arc * 1.6, 1.0)
                spread[i, j] = min(max(1 - .78 * (fold * (1 - backing) + (1 - fold) * backing), .22), 1.0)
                z0, z1 = AZ0[j], AZ1[j]
                th = (z0 + z1) / 2 + (z1 - z0) / 2 * amp * (2 * g - 1)
                el = EL_DOWN + EL_LIFT * arc + tilt[i] * f0 * (.5 - g) * .9
                ext = leg * (1 - .30 * arc)
                if lie[i] > .3 and j >= 2:                          # lying in the warm: the hind legs stretched out behind and splayed, slack on the wood, the knee a little bent (the film, 3:26 to 3:40;
                    th, el, ext = np.radians(138.0), np.radians(-32.0), leg * .86       # round 3 of the world: at 158 and -14 they stuck out level behind like two rods)
                    spread[i, j] = .7
                elif lie[i] > .3 and grounded[i] >= 2:              # and its shell down on what it lies on: the front feet out to the sides, elbows bent, on the wood (the film, 3:06 to 3:40)
                    th, el, ext = np.radians(74.0), np.radians(-40.0), leg * .74
                    spread[i, j] = .6
                az[i, j] = th
                tx, ty, tz = hx + s_ * np.sin(th) * np.cos(el) * ext, hy + np.sin(el) * ext, hz - np.cos(th) * np.cos(el) * ext
                most = (.10 if lie[i] > .3 else 1.2) * dt
                mx, my, mz = tx - q[i, j, 0], ty - q[i, j, 1], tz - q[i, j, 2]
                m = min(1.0, most / max(np.sqrt(mx * mx + my * my + mz * mz), 1e-9))
                q[i, j, 0] += mx * m; q[i, j, 1] += my * m; q[i, j, 2] += mz * m
                if feeling and not upset and loose[i] < .5 and state[i, p] != REACH and ((go[i] > .3 and lie[i] < .3) or (lie[i] >= .3 and j < 2 and not afloat and grounded[i] < 2)):
                    if _feel(X[i], Ri, Li, j, turn[i], stopped, down[i], going[i], geo, i, sC, sR, sRot, sroom, K, found):
                        state[i, j], ru[i, j] = REACH, 0.0
                        for c in range(3):
                            H[i, j, c], nH[i, j, c], q0[i, j, c] = found[c], found[3 + c], q[i, j, c]
                        on[i, j], who[i, j] = int(found[6]), int(found[7])
            elif state[i, j] == REACH:
                # to a place it has felt: up off the surface and over, and down on it
                dx, dy, dz = H[i, j, 0] - X[i, 0], H[i, j, 1] - X[i, 1], H[i, j, 2] - X[i, 2]
                gx = Ri[0, 0] * dx + Ri[1, 0] * dy + Ri[2, 0] * dz
                gy = Ri[0, 1] * dx + Ri[1, 1] * dy + Ri[2, 1] * dz
                gz = Ri[0, 2] * dx + Ri[1, 2] * dy + Ri[2, 2] * dz
                far = np.sqrt((gx - q0[i, j, 0]) ** 2 + (gy - q0[i, j, 1]) ** 2 + (gz - q0[i, j, 2]) ** 2)
                ru[i, j] = min(ru[i, j] + dt * max(go[i], .5) / (far / K[2] + .16), 1.0)
                u = ru[i, j]
                g, arc = (1 - np.cos(np.pi * u)) / 2, np.sin(np.pi * u) * min(far / .06, 1.0)
                lift = .30 * leg * arc
                q[i, j, 0] = q0[i, j, 0] + (gx - q0[i, j, 0]) * g + s_ * .25 * lift
                q[i, j, 1] = q0[i, j, 1] + (gy - q0[i, j, 1]) * g + lift
                q[i, j, 2] = q0[i, j, 2] + (gz - q0[i, j, 2]) * g
                spread[i, j] = .5
                hipfar = np.sqrt((gx - hx) ** 2 + (gy - hy) ** 2 + (gz - hz) ** 2)
                if hipfar > 1.10 * leg:                             # the shell has moved away from it meanwhile
                    state[i, j] = ROW
                elif u >= 1.0:
                    state[i, j] = HOLD
                    a[i, j, 0], a[i, j, 1], a[i, j, 2] = gx, gy, gz
                    tense[i, j] = load[i, j] = slip[i, j] = stall[i, j] = done[i, j] = alone[i, j] = 0.0
            if state[i, j] == HOLD:
                # the foot stays where it is in the world. The programme draws `a`, where the leg would have the foot, back along the shell and
                # down under the hip, as fast as its load lets a muscle shorten; the leg is a spring from the hold to `a`, only so strong
                spread[i, j] = .9
                cx = cy = cz = 0.0
                if who[i, j] >= 0:                                    # a hold on another turtle's shell goes where that goes
                    cx, cy, cz = _rides(who[i, j], X, xi, H[i, j, 0], H[i, j, 1], H[i, j, 2])
                    H[i, j, 0] += cx * dt; H[i, j, 1] += cy * dt; H[i, j, 2] += cz * dt
                dx, dy, dz = H[i, j, 0] - X[i, 0], H[i, j, 1] - X[i, 1], H[i, j, 2] - X[i, 2]
                q[i, j, 0] = Ri[0, 0] * dx + Ri[1, 0] * dy + Ri[2, 0] * dz
                q[i, j, 1] = Ri[0, 1] * dx + Ri[1, 1] * dy + Ri[2, 1] * dz
                q[i, j, 2] = Ri[0, 2] * dx + Ri[1, 2] * dy + Ri[2, 2] * dz
                h_ = _hill(load[i, j]) * go[i]
                pair = state[i, p] == HOLD or done[i, j] > 0 or (j >= 2 and (state[i, 0] == HOLD or state[i, 1] == HOLD))
                alone[i, j] = 0.0 if pair else alone[i, j] + dt       # it does not pull until its partner across has a hold too, or it would only swing
                pair = pair or alone[i, j] > 1.0                      # (but one that lies tipped, its other side in the air, swings itself off)
                h_ *= (1.0 if pair else 0.0) * (1 - brace if j >= 2 else 1 - .5 * brace)      # round; a hold that nobody joins is given up
                hand = state[i, 0] == HOLD or state[i, 1] == HOLD
                heave = 1.0 - min(rear * BACKS, 1.0) if (j >= 2 and not hand) else 1.0     # reared up with no hand on anything, its hind legs do not heave it higher:
                h_ *= heave                                           # it would only go over backwards (Run 5: off another's back at 49 degrees)
                rolls = Ri[1, 0]                                      # how far its right side is raised: the legs level the shell
                stand = hy - ((STAND_AT + HIGH * abs(turn[i]) * (1 - stopped) * (1 - rear) * (under[i] < .3)) * (1 - lie[i]) + (HIP[0, 1] - FLOOR_Y) * lie[i] - s_ * min(max(.25 * rolls, -.07), .07) - f0 * .16 * rear) * Li
                V = K[3] * h_ * min(max(1 - (a[i, j, 1] - stand) / (.22 * Li), .15), 1.0)       # first up, then on: a hold above it is pulled down under it
                if under[i] < .15:                                    # on dry ground it faces the way it means to go before it goes: or it walks off an edge sideways
                    V *= 1 - .8 * min(max((abs(turn[i]) - .6) / .4, 0.0), 1.0) * (1 - stopped)
                w_ = -turn[i] * K[4] * h_                             # turning on its feet: the hold is swept round the shell's middle
                bx = -(going[i, 0] * V + w_ * a[i, j, 2])
                bz = -going[i, 2] * V + w_ * a[i, j, 0]
                m = min(np.sqrt(pull[i, j, 0] ** 2 + pull[i, j, 1] ** 2 + pull[i, j, 2] ** 2) / STRONG[j], 1.0)
                rate = RAISE * (max(h_, _hill(m) * go[i]) if on[i, j] == 0 else h_) if stand < a[i, j, 1] else LOWER * max(go[i], lie[i])
                by = min(max((stand - a[i, j, 1]) / dt, -rate), rate)
                if by < 0.0:                                          # (the hips lifted by a hind leg, likewise)
                    by *= heave
                if going[i, 1] > 0 and a[i, j, 1] > hy - .8 * leg:        # going up along what stops it: every foot is pushed down
                    by = min(by, 0.0) - going[i, 1] * K[3] * h_
                bx += (q[i, j, 0] - a[i, j, 0]) / .8                       # what only squeezes is let go: sideways, and against what stops it
                if grounded[i] > 0 and a[i, j, 1] > q[i, j, 1]:            # and down onto what its belly already lies on: that would only pin it there
                    # (but once it is mostly out of the water and nose up, its front claws do hold it down: that tips it over the edge and keeps it from
                    # toppling back)
                    ease = 1.0 if j >= 2 else min(max(1 - rear * 3, (under[i] - .15) / .25, 0.0), 1.0)
                    by = by * (1 - ease) + (min(by, 0.0) + (q[i, j, 1] - a[i, j, 1]) / .15) * ease
                c_ = ((q[i, j, 0] - a[i, j, 0]) * px + (q[i, j, 1] - a[i, j, 1]) * py + (q[i, j, 2] - a[i, j, 2]) * pz) * stopped / .4
                if c_ < 0:
                    bx += c_ * px; by += c_ * py; bz += c_ * pz
                a[i, j, 0] += bx * dt; a[i, j, 1] += by * dt; a[i, j, 2] += bz * dt
                rx = Ri[0, 0] * a[i, j, 0] + Ri[0, 1] * a[i, j, 1] + Ri[0, 2] * a[i, j, 2]
                ry = Ri[1, 0] * a[i, j, 0] + Ri[1, 1] * a[i, j, 1] + Ri[1, 2] * a[i, j, 2]
                rz = Ri[2, 0] * a[i, j, 0] + Ri[2, 1] * a[i, j, 1] + Ri[2, 2] * a[i, j, 2]
                ux = vx - cx + oy * rz - oz * ry + Ri[0, 0] * bx + Ri[0, 1] * by + Ri[0, 2] * bz
                uy = vy - cy + oz * rx - ox * rz + Ri[1, 0] * bx + Ri[1, 1] * by + Ri[1, 2] * bz
                uz = vz - cz + ox * ry - oy * rx + Ri[2, 0] * bx + Ri[2, 1] * by + Ri[2, 2] * bz
                tense[i, j] = min(tense[i, j] + dt / TENSE, 1.0)
                most = STRONG[j] * W_ * tense[i, j]
                fx = SPRING * W_ * (dx - rx) - DAMP * W_ * ux
                fy = SPRING * W_ * (dy - ry) - DAMP * W_ * uy
                fz = SPRING * W_ * (dz - rz) - DAMP * W_ * uz
                size = np.sqrt(fx * fx + fy * fy + fz * fz)
                m = min(1.0, most / max(size, 1e-9))
                nx, ny, nz = nH[i, j, 0], nH[i, j, 1], nH[i, j, 2]
                fn = (fx * nx + fy * ny + fz * nz) * m
                gx, gy, gz = fx * m - fn * nx, fy * m - fn * ny, fz * m - fn * nz
                fn = max(fn, -PULL_OFF[j] * W_ * (1.0 if on[i, j] != 0 else .3))
                bear = GRIP * max(fn, 0.0) + (HOOK[j] if on[i, j] != 0 else .15) * W_
                st = np.sqrt(gx * gx + gy * gy + gz * gz)
                slip[i, j] = slip[i, j] + dt if st > bear * 1.10 else 0.0
                m = min(1.0, bear / max(st, 1e-9))
                fx, fy, fz = gx * m + fn * nx, gy * m + fn * ny, gz * m + fn * nz
                # a leg pulls no harder than its strength and what the hold bears: past that it does not wind up, it gives
                pulled = np.sqrt(fx * fx + fy * fy + fz * fz)
                # what it feels as load: its own strength being used up, or the claws beginning to give. Either way it draws slower, so a hold is not torn out
                load[i, j] += (min(max(pulled / max(most, 1e-9), (st / bear - .35) / .55), 1.0) - load[i, j]) * min(dt / .05, 1.0)
                m = (1 - min(pulled / max(size, 1e-9), 1.0)) * min(dt / .10, 1.0)
                for c in range(3):
                    a[i, j, c] += (q[i, j, c] - a[i, j, c]) * m
                e = e0 + FEET + j
                push[e, 0] += fx; push[e, 1] += fy; push[e, 2] += fz
                pull[i, j, 0], pull[i, j, 1], pull[i, j, 2] = fx / W_, fy / W_, fz / W_
                eff += np.sqrt(fx * fx + fy * fy + fz * fz) / W_
                if who[i, j] >= 0:                                    # what it stands on is another turtle: that one is pushed as hard the other way
                    _push_at(wr, who[i, j], X, H[i, j, 0], H[i, j, 1], H[i, j, 2], -fx, -fy, -fz)
                # it lets go when the stroke is done and its partner across has a hold (or the shell lies or floats); when the hold slips; when the
                # shell has gone on past its reach; when it has pulled with all it has and got nowhere
                hipfar = np.sqrt((q[i, j, 0] - hx) ** 2 + (q[i, j, 1] - hy) ** 2 + (q[i, j, 2] - hz) ** 2)
                far_ = hipfar > 1.12 * leg
                gone = -((a[i, j, 0] - hx) * going[i, 0] + (a[i, j, 1] - hy) * going[i, 1] + (a[i, j, 2] - hz) * going[i, 2])       # how far behind its hip, the way it goes
                finished = gone >= -ROW_R[j] * leg
                done[i, j] = done[i, j] + dt * go[i] if finished else 0.0
                stall[i, j] = stall[i, j] + dt if (load[i, j] > .90 and go[i] > .5) else 0.0
                gone = -((a[i, p, 0] - HIP[p, 0] * Li) * going[i, 0] + (a[i, p, 1] - HIP[p, 1] * Li) * going[i, 1] + (a[i, p, 2] - HIP[p, 2] * Li) * going[i, 2])
                fresh = gone < (-ROW_R[p] - .3 * (ROW_F[p] - ROW_R[p])) * leg
                steady = (state[i, p] == HOLD and fresh) or (state[i, p] != REACH and (done[i, j] > .5 or (grounded[i] >= 2 and done[i, j] > .1)))
                laid = lie[i] > .8 and (j >= 2 or grounded[i] >= 2)          # lying, with its shell down: no leg holds it any more
                laid = laid and (grounded[i] >= 3 or np.sqrt(pull[i, j, 0] ** 2 + pull[i, j, 1] ** 2 + pull[i, j, 2] ** 2) < LAID)
                # (mend, 25 Dec: and only once the leg has let the shell down onto what it lies on. All four let go at once while it still stood 40 degrees
                # nose up on the log's edge, and it fell 12 degrees in a tenth of a second: the keeper's snap)
                under_ = j < 2 and (q[i, j, 0] / (UNDER[0] * Li)) ** 2 + (q[i, j, 2] / (UNDER[1] * Li)) ** 2 < 1.0       # the shell has come over its hand
                if j < 2 and not under_ and Ri[1, 1] < STEEP and Ri[1, 2] < 0 and not (state[i, p] == HOLD and tense[i, p] > .9 and (state[i, 2] == HOLD or state[i, 3] == HOLD)):
                    finished = False
                    stall[i, j] = 0.0
                if under_ and (state[i, p] == HOLD or state[i, 2] == HOLD or state[i, 3] == HOLD):
                    finished, steady = True, True                         # it lets go and reaches again, as long as another foot holds
                if laid or upset or loose[i] > .5 or slip[i, j] > .40 or far_ or alone[i, j] > K[6] or (go[i] > .3 and brace < .1 and ((finished and steady) or (stall[i, j] > K[5] and state[i, p] == HOLD))):
                    why[i, 0 if laid or loose[i] > .5 else 1 if slip[i, j] > .40 else 2 if far_ else 3 if finished else 4] += 1
                    pull[i, j, 0] = pull[i, j, 1] = pull[i, j, 2] = 0.0
                    state[i, j] = ROW
                    ph[i, j] = DUTY + GLIDE + .02
                    if not laid and not upset and loose[i] < .5 and go[i] > .3 and state[i, p] != REACH and _feel(X[i], Ri, Li, j, turn[i], stopped, down[i], going[i], geo, i, sC, sR, sRot, sroom, K, found):
                        if (found[0] - H[i, j, 0]) ** 2 + (found[1] - H[i, j, 1]) ** 2 + (found[2] - H[i, j, 2]) ** 2 > 4e-4:
                            state[i, j], ru[i, j] = REACH, 0.0
                            for c in range(3):
                                H[i, j, c], nH[i, j, c], q0[i, j, c] = found[c], found[3 + c], q[i, j, c]
                            on[i, j], who[i, j] = int(found[6]), int(found[7])
            else:
                pull[i, j, 0] = pull[i, j, 1] = pull[i, j, 2] = 0.0
                # a free foot does not go through things: it is laid on them
                fx = X[i, 0] + Ri[0, 0] * q[i, j, 0] + Ri[0, 1] * q[i, j, 1] + Ri[0, 2] * q[i, j, 2]
                fy = X[i, 1] + Ri[1, 0] * q[i, j, 0] + Ri[1, 1] * q[i, j, 1] + Ri[1, 2] * q[i, j, 2]
                fz = X[i, 2] + Ri[2, 0] * q[i, j, 0] + Ri[2, 1] * q[i, j, 1] + Ri[2, 2] * q[i, j, 2]
                d, nx, ny, nz, _k, _o, _c = _solid(fx, fy, fz, geo, True, i, sC, sR, sRot, sroom)
                if d > 0:
                    for c in range(3):
                        q[i, j, c] += min(d, .6 * dt) * (Ri[0, c] * nx + Ri[1, c] * ny + Ri[2, c] * nz)
        effort[i] = eff
        # -- the pieces: where each is in the shell's frame, which way it faces
        for k in range(N_STA):
            e = e0 + k
            pr[e, 0], pr[e, 1], pr[e, 2] = 0.0, STA_MID[k] * Li, STA[k] * Li
        cu, su, cy, sy = np.cos(look[i, 1]), np.sin(look[i, 1]), np.cos(look[i, 0]), np.sin(look[i, 0])
        dx, dy, dz = sy * cu, su, -cy * cu
        far = (out[i] * NECK * .6 + HEAD * .5) * Li
        e = e0 + HEAD_AT
        pr[e, 0], pr[e, 1], pr[e, 2] = NECK_AT[0] * Li + dx * far, NECK_AT[1] * Li + dy * far, NECK_AT[2] * Li + dz * far
        pt[e, 0], pt[e, 1], pt[e, 2] = -dx, -dy, -dz
        pn[e, 0], pn[e, 1], pn[e, 2] = cy, 0.0, sy
        pb[e, 0], pb[e, 1], pb[e, 2] = -sy * su, cu, cy * su
        for j in range(4):
            e = e0 + FEET + j
            hx, hy, hz = HIP[j, 0] * Li, HIP[j, 1] * Li, HIP[j, 2] * Li
            dx, dy, dz = q[i, j, 0] - hx, q[i, j, 1] - hy, q[i, j, 2] - hz
            m = max(np.sqrt(dx * dx + dy * dy + dz * dz), 1e-6)
            dx, dy, dz = dx / m, dy / m, dz / m
            if state[i, j] != ROW:
                az[i, j] = np.pi / 2
            fx, fy, fz = SIDE[j] * np.cos(az[i, j]), 0.0, np.sin(az[i, j])                     # the web faces along the sweep
            m = fx * dx + fz * dz
            fx, fy, fz = fx - m * dx, -m * dy, fz - m * dz
            m = max(np.sqrt(fx * fx + fy * fy + fz * fz), 1e-6)
            fx, fy, fz = fx / m, fy / m, fz / m
            mid = .5 * FOOT_LONG[j] * Li                                                      # the paddle is the webbed foot past the ankle: it pushes the water at its middle (v2)
            pr[e, 0], pr[e, 1], pr[e, 2] = q[i, j, 0] + dx * mid, q[i, j, 1] + dy * mid, q[i, j, 2] + dz * mid
            pt[e, 0], pt[e, 1], pt[e, 2] = dx, dy, dz
            pn[e, 0], pn[e, 1], pn[e, 2] = fx, fy, fz
            pb[e, 0], pb[e, 1], pb[e, 2] = dy * fz - dz * fy, dz * fx - dx * fz, dx * fy - dy * fx
        for k in range(3):
            pr[e0 + CON + k, 0], pr[e0 + CON + k, 1], pr[e0 + CON + k, 2] = HAND[k, 0] * Li, HAND[k, 1] * Li, HAND[k, 2] * Li
        # -- how much of each piece is under water; what is out of it weighs what it weighs and moves no water
        sums, whole = 0.0, 0.0
        for k in range(CON):
            e = e0 + k
            half = .05 * Li
            if k < N_STA:
                half = (abs(Ri[1, 1]) * STA_TALL[k] / 2 + .7 * abs(Ri[1, 0]) * STA_WIDE[k] / 2 + abs(Ri[1, 2]) * STA_DS / 2) * Li
            elif k >= FEET:
                half = .03 * Li
            y = X[i, 1] + Ri[1, 0] * pr[e, 0] + Ri[1, 1] * pr[e, 1] + Ri[1, 2] * pr[e, 2]
            wet = min(max((wl + half - y) / (2 * half), 0.0), 1.0)
            wets[e] = wet
            if k < N_STA:
                sums += wet * base[e, 0]
                whole += base[e, 0]
                rx, ry, rz = 0.0, 0.0, 0.0
                rx = Ri[0, 0] * pr[e, 0] + Ri[0, 1] * pr[e, 1] + Ri[0, 2] * pr[e, 2]
                ry = Ri[1, 0] * pr[e, 0] + Ri[1, 1] * pr[e, 1] + Ri[1, 2] * pr[e, 2]
                rz = Ri[2, 0] * pr[e, 0] + Ri[2, 1] * pr[e, 1] + Ri[2, 2] * pr[e, 2]
                # slow water's friction on a shell that rocks, and on one that bobs where it cuts the surface (the waves it makes); not on one that swims
                # through it: that is the pieces' own drag (mend, 25 Dec: on the whole velocity it was ten times the shell's drag at 10 cm/s, and a
                # turtle rowing hard made 2 to 4 cm/s)
                c = CALM * base[e, 0] * wet
                bob = 4 * wet * (1 - wet) * vy
                push[e, 0] -= c * (oy * rz - oz * ry); push[e, 1] -= c * (bob + oz * rx - ox * rz); push[e, 2] -= c * (ox * ry - oy * rx)
            push[e, 1] -= base[e, 0] * 9.81 * (1 - wet)
            f = wet * (spread[i, k - FEET] if k >= FEET else 1.0)
            mn[e], mb[e], kn[e], kb[e], kt[e] = base[e, 1] * wet, base[e, 2] * wet, base[e, 3] * f, base[e, 4] * wet, base[e, 5] * wet
            sn[e], sb[e], kroll[e] = base[e, 6] * wet, base[e, 7] * wet, base[e, 8] * wet
            iroll[e] = roll_body[e] + roll_water[e] * wet
        under[i] = sums / whole
        # -- the shell on solids: a spring out of the solid, and friction that truly sticks (each point remembers where it took hold)
        stiff = W_ / 3 / GIVE
        damp = 2 * np.sqrt(stiff * W_ / 9.81 / 3) * .7
        grounded[i] = 0
        ax_, ay_, az_ = 0.0, 0.0, 0.0
        wside = 0.0                                                   # which side of it is against glass or a wall: + right
        # a shove is for a shell that is stuck: none once it moves, or it is thrown (24 Dec: turtles flew about in the water at 1.5 m/s)
        still = max(1 - np.sqrt(vx * vx + vy * vy + vz * vz) / .30, 0.0) * max(1 - np.sqrt(ox * ox + oy * oy + oz * oz) / 3.0, 0.0)
        kick = KICK * still * max(np.sin(5.0 * t + 1.7 * i), 0.0) if loose[i] > .5 and Ri[1, 1] < .6 else 0.0
        for k in range(len(TOUCH)):
            hx, hy, hz = TOUCH[k, 0] * Li, TOUCH[k, 1] * Li, TOUCH[k, 2] * Li
            rx = Ri[0, 0] * hx + Ri[0, 1] * hy + Ri[0, 2] * hz
            ry = Ri[1, 0] * hx + Ri[1, 1] * hy + Ri[1, 2] * hz
            rz = Ri[2, 0] * hx + Ri[2, 1] * hy + Ri[2, 2] * hz
            px, py, pz = X[i, 0] + rx, X[i, 1] + ry, X[i, 2] + rz
            d, nx, ny, nz, kind, o, which = _solid(px, py, pz, geo, True, i, sC, sR, sRot, sroom)
            if d <= 0:
                has[i, k] = False
                continue
            deepest[i, min(kind, 4)] = max(deepest[i, min(kind, 4)], d)
            if kind == 3:
                wside += TOUCH[k, 0]
            ux, uy, uz = vx + oy * rz - oz * ry, vy + oz * rx - ox * rz, vz + ox * ry - oy * rx
            if o >= 0:
                cx, cy, cz = _rides(o, X, xi, px, py, pz)
                ux -= cx; uy -= cy; uz -= cz
                if has[i, k]:
                    anchor[i, k, 0] += cx * dt; anchor[i, k, 1] += cy * dt; anchor[i, k, 2] += cz * dt
            vn = ux * nx + uy * ny + uz * nz
            firm = 1 + min((d / .010) ** 2, 9.0)                       # soft where it rests, firm where it is thrown: a shell does not sink into a rock
            press = max(min(stiff * firm * d, 6 * W_) * min(max(1.2 - vn / .25, 0.0), 1.0) - damp * vn, 0.0)      # shells and sand give nothing back: what already comes out is pushed no more
            if kick > 0 and k >= 12:                                  # stuck: the legs beside its rim shove off whatever is there
                press += kick * W_
            if not has[i, k]:
                has[i, k] = True
                anchor[i, k, 0], anchor[i, k, 1], anchor[i, k, 2] = px, py, pz
            dx, dy, dz = px - anchor[i, k, 0], py - anchor[i, k, 1], pz - anchor[i, k, 2]
            m = dx * nx + dy * ny + dz * nz
            c = .5 * damp
            tx, ty, tz = ux - vn * nx, uy - vn * ny, uz - vn * nz
            fx, fy, fz = -stiff * (dx - m * nx) - c * tx, -stiff * (dy - m * ny) - c * ty, -stiff * (dz - m * nz) - c * tz
            size = np.sqrt(fx * fx + fy * fy + fz * fz)
            cap = RUBS[min(kind, 3)] * press if kind != 4 else .25 * press
            if size > cap:                                            # it slides: the memory follows
                m = cap / max(size, 1e-9)
                fx, fy, fz = fx * m, fy * m, fz * m
                anchor[i, k, 0], anchor[i, k, 1], anchor[i, k, 2] = px + (fx + c * tx) / stiff, py + (fy + c * ty) / stiff, pz + (fz + c * tz) / stiff
            fx, fy, fz = fx + press * nx, fy + press * ny, fz + press * nz
            _push_at(wr, i, X, px, py, pz, fx, fy, fz)
            met[i, min(kind, 4)] += 1
            if o >= 0:
                _push_at(wr, o, X, px, py, pz, -fx, -fy, -fz)
            d2, mx, my, mz, kind2, o2, _c = _solid(px, py, pz, geo, True, i, sC, sR, sRot, sroom, which)
            if d2 > 0:                                                # it is in a corner: the other thing pushes as well (without this a corner lets it in)
                deepest[i, min(kind2, 4)] = max(deepest[i, min(kind2, 4)], d2)
                vm = ux * mx + uy * my + uz * mz
                m = max(min(stiff * (1 + min((d2 / .010) ** 2, 9.0)) * d2, 6 * W_) * min(max(1.2 - vm / .25, 0.0), 1.0) - damp * vm, 0.0)
                _push_at(wr, i, X, px, py, pz, m * mx, m * my, m * mz)
                met[i, min(kind2, 4)] += 1
                if o2 >= 0:
                    _push_at(wr, o2, X, px, py, pz, -m * mx, -m * my, -m * mz)
            if k < 12 and press > .02 * W_:
                grounded[i] += 1
            if TOUCH[k, 2] < -.2 or k == 12:                              # what presses on its front
                ax_ += press * nx / W_; ay_ += press * ny / W_; az_ += press * nz / W_
        # -- on its back: the neck reaches out to one side and thrusts against what is there, in bursts, until the shell rolls over (photographs and films of
        # side-necked turtles righting themselves: the neck does it, not the legs)
        # It rocks the shell over: it thrusts while the raised side is rising (or the shell is all but still) and rests while it falls back, in time with the
        # shell's own swing (world round 4: on a fixed clock, and damped by the very roll it made, one lay on its back on the bank for over a minute).
        sd = 1.0 if Ri[1, 0] + .35 * np.sin(.41 * t + i) >= 0 else -1.0           # the side that is up already; now and then the other
        if Ri[1, 1] < .40 and wside * (1.0 if Ri[1, 0] >= 0 else -1.0) > 0:       # but its raised edge is against glass or a wall (world round 4, in a corner): the other way, for a while
            rock[i] = -8.0 if Ri[1, 0] >= 0 else 8.0
        over = Ri[1, 1] < .40 and under[i] < .7
        if rock[i] != 0.0:
            sd = 1.0 if rock[i] > 0 else -1.0
            if not over:
                rock[i] = 0.0
            elif abs(rock[i]) <= TRY_SIDE[1]:                                 # that side has not brought it over: the other one (v2: one lay on its back in the
                rock[i] = -sd * TRY_SIDE[0]                                   # gully between the log and the bank for four minutes, thrusting always one way)
            else:
                rock[i] = max(rock[i] - dt, TRY_SIDE[1]) if rock[i] > 0 else min(rock[i] + dt, -TRY_SIDE[1])
        elif over:
            rock[i] = sd * TRY_SIDE[0]
        rising = sd * (oz * Ri[0, 0] - ox * Ri[2, 0])                             # how fast that side's edge rises, radians a second
        if Ri[1, 1] < .40 and under[i] < .7 and rising > -.15:                   # (afloat its lungs right it)
            hx, hz = sd * RIGHTS[0] * Li, RIGHTS[1] * Li
            rx, ry, rz = Ri[0, 0] * hx + Ri[0, 2] * hz, Ri[1, 0] * hx + Ri[1, 2] * hz, Ri[2, 0] * hx + Ri[2, 2] * hz
            d = 0.0
            while d < RIGHTS[2] * Li and _solid(X[i, 0] + rx, X[i, 1] + ry - d, X[i, 2] + rz, geo, True, i, sC, sR, sRot, sroom, -1)[0] <= 0:
                d += .02
            if d < RIGHTS[2] * Li:
                _push_at(wr, i, X, X[i, 0] + rx, X[i, 1] + ry, X[i, 2] + rz, 0.0, RIGHTS[3] * W_ * (1 - under[i]) * max(1 - np.sqrt(vx * vx + vy * vy + vz * vz) / .30, 0.0) * (1 - .35 * d / (RIGHTS[2] * Li)), 0.0)
        m = min(dt / .15, 1.0)
        wall[i, 0] += (ax_ - wall[i, 0]) * m; wall[i, 1] += (ay_ - wall[i, 1]) * m; wall[i, 2] += (az_ - wall[i, 2]) * m
    # -- what touches each shell, as a push at its middle and two more an arm's length out that make the couple (in its own frame)
    for i in range(N):
        shoved[i] = np.sqrt(wr[i, 0] ** 2 + wr[i, 1] ** 2 + wr[i, 2] ** 2) / Wt[i]
        if not awake[i]:
            continue
        Ri, e, Li = R[i], i * PER + CON, L[i]
        f = np.zeros(3); c_ = np.zeros(3)
        for a_ in range(3):
            f[a_] = Ri[0, a_] * wr[i, 0] + Ri[1, a_] * wr[i, 1] + Ri[2, a_] * wr[i, 2]
            c_[a_] = Ri[0, a_] * wr[i, 3] + Ri[1, a_] * wr[i, 4] + Ri[2, a_] * wr[i, 5]
        by, bz, cy = c_[2] / Li, -c_[1] / Li, -c_[0] / Li
        for a_ in range(3):
            push[e, a_] = Ri[a_, 0] * f[0] + Ri[a_, 1] * (f[1] - by - cy) + Ri[a_, 2] * (f[2] - bz)
            push[e + 1, a_] = Ri[a_, 1] * by + Ri[a_, 2] * bz
            push[e + 2, a_] = Ri[a_, 1] * cy


@fast
def _sheds(R, xi, Pi, pr, pt, pn, pb, mn, mb, iroll, had):
    """Water that a piece no longer moves, because it has come out of it, takes its own momentum with it. swim.py holds the momentum and takes these numbers as
    fixed: without this the water's share would pass to the shell each time it broke the surface (24 Dec: one that tumbled there was going 6 m/s in a second).
    Going in needs nothing: the water it now has to move is brought up to speed by the shell, which slows: a splash. `had`: the numbers of the step before."""
    r, t, n, b, g = np.empty(3), np.empty(3), np.empty(3), np.empty(3), np.empty(3)
    for e in range(len(mn)):
        i = e // PER
        dn, db, dr = had[e, 0] - mn[e], had[e, 1] - mb[e], had[e, 2] - iroll[e]
        had[e, 0], had[e, 1], had[e, 2] = mn[e], mb[e], iroll[e]
        dn, db, dr = max(dn, 0.0), max(db, 0.0), max(dr, 0.0)
        if dn + db + dr <= 0:
            continue
        for c in range(3):
            r[c] = R[i, c, 0] * pr[e, 0] + R[i, c, 1] * pr[e, 1] + R[i, c, 2] * pr[e, 2]
            t[c] = R[i, c, 0] * pt[e, 0] + R[i, c, 1] * pt[e, 1] + R[i, c, 2] * pt[e, 2]
            n[c] = R[i, c, 0] * pn[e, 0] + R[i, c, 1] * pn[e, 1] + R[i, c, 2] * pn[e, 2]
            b[c] = R[i, c, 0] * pb[e, 0] + R[i, c, 1] * pb[e, 1] + R[i, c, 2] * pb[e, 2]
        v0 = xi[i, 0] + xi[i, 4] * r[2] - xi[i, 5] * r[1]
        v1 = xi[i, 1] + xi[i, 5] * r[0] - xi[i, 3] * r[2]
        v2 = xi[i, 2] + xi[i, 3] * r[1] - xi[i, 4] * r[0]
        vn, vb = dn * (v0 * n[0] + v1 * n[1] + v2 * n[2]), db * (v0 * b[0] + v1 * b[1] + v2 * b[2])
        roll = dr * (xi[i, 3] * t[0] + xi[i, 4] * t[1] + xi[i, 5] * t[2])
        for c in range(3):
            g[c] = vn * n[c] + vb * b[c]
        Pi[i, 0] -= g[0]; Pi[i, 1] -= g[1]; Pi[i, 2] -= g[2]
        Pi[i, 3] -= r[1] * g[2] - r[2] * g[1] + roll * t[0]
        Pi[i, 4] -= r[2] * g[0] - r[0] * g[2] + roll * t[1]
        Pi[i, 5] -= r[0] * g[1] - r[1] * g[0] + roll * t[2]


@fast
def _ways(j, L, f, az, h, n, up, ankle, toe, palm):
    """Which way a foot lies, in the shell's frame. `f`: where the motion has it (a free foot's ankle; the hold itself for one that holds). `h`: 0 rowing
    or lifted .. 1 on a hold, its sole on the surface that faces `n`. -> ankle, the way the toes point, the way the sole faces."""
    s = SIDE[j]
    fore = j < 2
    d0, d1, d2 = f[0] - ROOT[j, 0] * L, f[1] - ROOT[j, 1] * L, f[2] - ROOT[j, 2] * L
    m = max(np.sqrt(d0 * d0 + d1 * d1 + d2 * d2), 1e-6)
    d0, d1, d2 = d0 / m, d1 / m, d2 / m + (0.0 if fore else .125)
    p0, p2 = s * np.cos(az), np.sin(az)
    # on a surface: the toes run on ahead and out along it, and up it where it stands across the way
    a0, a1, a2 = (s * .42, 0.0, -.90) if fore else (s * .80, 0.0, (-.35 if f[2] < .52 * L else .55))
    c = a0 * n[0] + a1 * n[1] + a2 * n[2]
    b = max(-c, 0.0)
    a0, a1, a2 = a0 - c * n[0], a1 - c * n[1], a2 - c * n[2]
    u = up[0] * n[0] + up[1] * n[1] + up[2] * n[2]
    a0, a1, a2 = a0 + b * (up[0] - u * n[0]), a1 + b * (up[1] - u * n[1]), a2 + b * (up[2] - u * n[2])
    m = max(np.sqrt(a0 * a0 + a1 * a1 + a2 * a2), 1e-6)
    a0, a1, a2 = a0 / m, a1 / m, a2 / m
    ball, high = FOOT_BALL[j], FOOT_HIGH[j]
    b = (high - .010) / ball
    t0, t1, t2 = a0 - n[0] * b, a1 - n[1] * b, a2 - n[2] * b
    m = np.sqrt(t0 * t0 + t1 * t1 + t2 * t2)
    toe[0], toe[1], toe[2] = d0 * (1 - h) + t0 / m * h, d1 * (1 - h) + t1 / m * h, d2 * (1 - h) + t2 / m * h
    palm[0], palm[1], palm[2] = p0 * (1 - h) - n[0] * h, -.55 * (1 - h) - n[1] * h, p2 * (1 - h) - n[2] * h      # free: back along the stroke and down (v2: the albino slider's hands, from below)
    for v in (toe, palm):
        m = max(np.sqrt(v[0] ** 2 + v[1] ** 2 + v[2] ** 2), 1e-6)
        v[0], v[1], v[2] = v[0] / m, v[1] / m, v[2] / m
    ankle[0], ankle[1], ankle[2] = f[0] + h * L * (n[0] * high - a0 * ball), f[1] + h * L * (n[1] * high - a1 * ball), f[2] + h * L * (n[2] * high - a2 * ball)


@fast
def _feet(dt, awake, X, R, L, sroom, geos, state, q, az, nH, firm, sole, ankle, toe, palm):
    """How each foot is drawn this tick: eased from one way of lying to the next, its toes laid along whatever they would go into, never inside the shell."""
    N = len(L)
    sC, sR, sRot = np.empty((N, 3)), np.empty((N, 3)), np.empty((N, 3, 3))
    for i in range(N):
        for c in range(3):
            sC[i, c] = X[i, c] + R[i, c, 1] * .045 * L[i]
            for d in range(3):
                sRot[i, c, d] = R[i, c, d]
        sR[i, 0], sR[i, 1], sR[i, 2] = .38 * L[i], .18 * L[i], .50 * L[i]
    a, t, p, n, up, w = np.empty(3), np.empty(3), np.empty(3), np.empty(3), np.empty(3), np.empty(3)
    for i in range(N):
        if not awake[i]:
            continue
        geo = geos[0] if sroom[i] == 0 else geos[1]
        Ri, Li = R[i], L[i]
        for c in range(3):
            up[c] = Ri[1, c]
        for j in range(4):
            want = 1.0 if state[i, j] == HOLD else .45 if state[i, j] == REACH else 0.0
            firm[i, j] += min(max(want - firm[i, j], -dt / .18), dt / .12)
            if state[i, j] != ROW:
                for c in range(3):
                    sole[i, j, c] += (nH[i, j, c] - sole[i, j, c]) * min(dt / .06, 1.0)
            for c in range(3):
                n[c] = Ri[0, c] * sole[i, j, 0] + Ri[1, c] * sole[i, j, 1] + Ri[2, c] * sole[i, j, 2]
            m = np.sqrt(n[0] ** 2 + n[1] ** 2 + n[2] ** 2)
            if m < 1e-3:
                n[0], n[1], n[2] = up[0], up[1], up[2]
            else:
                n[0], n[1], n[2] = n[0] / m, n[1] / m, n[2] / m
            _ways(j, Li, q[i, j], az[i, j], firm[i, j], n, up, a, t, p)
            # no further from its shoulder than its bones reach (v2: the skin is drawn on real bones, which do not stretch)
            rx, ry, rz = a[0] - ROOT[j, 0] * Li, a[1] - ROOT[j, 1] * Li, a[2] - ROOT[j, 2] * Li
            m = np.sqrt(rx * rx + ry * ry + rz * rz)
            if m > ARM_REACH[j] * Li:
                k = ARM_REACH[j] * Li / m
                a[0], a[1], a[2] = ROOT[j, 0] * Li + rx * k, ROOT[j, 1] * Li + ry * k, ROOT[j, 2] * Li + rz * k
            # the shell is no place for a foot: one that is under or in it is put out beside it
            x, y, z = a[0] / Li, a[1] / Li, a[2] / Li
            far = np.sqrt((x / .35) ** 2 + (z / .47) ** 2)
            if y > FLOOR_Y - .02 and far < 1.0:
                k = min((y - FLOOR_Y + .02) / .03, 1.0)
                x += (max(abs(x), .35 * np.sqrt(max(1 - (z / .47) ** 2, 0.0))) * SIDE[j] - x) * k
                a[0] = x * Li
            if y > RIM_Y - .055 and far < 1.12:                         # nor is the rim: it passes under that
                a[1] += (RIM_Y - .055 - y) * Li * min((1.12 - far) / .08, 1.0)
            # and nothing goes into wood, sand or glass
            long = (FOOT_LONG[j] + .030) * Li
            for turn in range(7):
                clear = True
                for c in range(3):
                    w[c] = X[i, c] + Ri[c, 0] * a[0] + Ri[c, 1] * a[1] + Ri[c, 2] * a[2]
                d, nx, ny, nz, _k, _o, _c = _solid(w[0], w[1], w[2], geo, True, i, sC, sR, sRot, sroom)
                flat = min(max(1.5 + d / (.075 * Li), 0.0), 1.0)      # close to something a foot is no blade on its edge: it turns its broad side to it
                if turn == 0 and flat > 0:
                    for c in range(3):
                        p[c] = p[c] * (1 - flat) - flat * (Ri[0, c] * nx + Ri[1, c] * ny + Ri[2, c] * nz)
                    m = max(np.sqrt(p[0] ** 2 + p[1] ** 2 + p[2] ** 2), 1e-6)
                    p[0], p[1], p[2] = p[0] / m, p[1] / m, p[2] / m
                d += .034 * Li
                if d > .002 * Li:
                    clear = False
                    for c in range(3):
                        a[c] += d * (Ri[0, c] * nx + Ri[1, c] * ny + Ri[2, c] * nz)
                for c in range(3):
                    w[c] = X[i, c] + Ri[c, 0] * (a[0] + t[0] * long) + Ri[c, 1] * (a[1] + t[1] * long) + Ri[c, 2] * (a[2] + t[2] * long)
                d, nx, ny, nz, _k, _o, _c = _solid(w[0], w[1], w[2], geo, True, i, sC, sR, sRot, sroom)
                d += .004 * Li
                if d > .002 * Li:
                    clear = False
                    for c in range(3):
                        t[c] += d / long * (Ri[0, c] * nx + Ri[1, c] * ny + Ri[2, c] * nz)
                    m = max(np.sqrt(t[0] ** 2 + t[1] ** 2 + t[2] ** 2), 1e-6)
                    t[0], t[1], t[2] = t[0] / m, t[1] / m, t[2] / m
                if clear:
                    break
            k = min(dt / .05, 1.0)
            for c in range(3):
                ankle[i, j, c] += (a[c] - ankle[i, j, c]) * k
                toe[i, j, c] += (t[c] - toe[i, j, c]) * k
                palm[i, j, c] += (p[c] - palm[i, j, c]) * k
            for v in (toe[i, j], palm[i, j]):
                m = max(np.sqrt(v[0] ** 2 + v[1] ** 2 + v[2] ** 2), 1e-6)
                v[0], v[1], v[2] = v[0] / m, v[1] / m, v[2] / m


def wrap(a):
    return (a + np.pi) % (2 * np.pi) - np.pi


def clip(v, lo, hi):
    return lo if v < lo else hi if v > hi else v


def yawed(yaw, pitch=0.0):
    """A body's axes (columns right, up, tail) looking along `yaw` (0: away from the glass, +90 degrees: to the viewer's right), nose up by `pitch`."""
    c, s, cp, sp = np.cos(yaw), np.sin(yaw), np.cos(pitch), np.sin(pitch)
    fwd = np.array([s * cp, sp, -c * cp])
    right = np.array([c, 0.0, s])
    return np.stack([right, np.cross(-fwd, right), -fwd], 1)

# ---------------------------------------------------------------------------------------------------------------- what it lives in

class Pool:
    """One enclosure's solid things as a turtle's shell and feet meet them: the ground on a grid, the thick limbs, the rocks."""

    CELL, U0, D0 = .005, -1.0, -.03

    def __init__(self, enclosure, half_wide: float):
        e = self.enclosure = enclosure
        self.wl, self.back, self.left, self.right = e.wl, e.depth, -half_wide, half_wide
        all_ = e.solids(leaves=False)
        caps = [s for s in all_ if s["k"] == "cap" and s["r"] >= .03]
        rocks = [s for s in all_ if s["k"] == "ell" and s["r"].min() >= .05]
        of = lambda c, k, shape=(-1, 3): np.array([s[k] for s in c], float).reshape(shape)      # noqa: E731
        us = self.U0 + self.CELL * np.arange(int(2.0 / self.CELL))
        ds = self.D0 + self.CELL * np.arange(int((self.back + .06) / self.CELL))
        gu, gd = np.meshgrid(us, ds)
        ground = e.height(np.stack([gu.ravel(), 0 * gu.ravel(), -gd.ravel()], 1)).reshape(gu.shape)
        self.geo = (np.ascontiguousarray(ground, float), self.U0, self.D0, self.CELL, of(caps, "a"), of(caps, "b"), of(caps, "r", -1),
                    of(rocks, "c"), of(rocks, "r"), of(rocks, "rot", (-1, 3, 3)), np.array([self.back, self.left, self.right], float))

    def touch(self, P, hard=True):
        """For points (m, 3): how deep each is in the nearest solid (metres, negative: clear), the way out, and what it is
        (0 sand, 1 wood, 2 rock, 3 glass or wall). `hard` False: only what a foot can hold (no glass, no walls)."""
        P = np.ascontiguousarray(P, np.float64)
        depth, way, kind = np.empty(len(P)), np.empty((len(P), 3)), np.empty(len(P), np.int64)
        _points(P, self.geo, hard, depth, way, kind)
        return depth, way, kind

    def water(self, u, d) -> float:
        """How deep the water is at (u, d behind the glass); negative over land."""
        H = self.geo[0]
        k, j = int(clip((d - self.D0) / self.CELL, 0, H.shape[0] - 1)), int(clip((u - self.U0) / self.CELL, 0, H.shape[1] - 1))
        return self.wl - float(H[k, j])

    def way(self, a, b, girth) -> bool:
        """Could a shell this thick swim straight from a to b?"""
        n = max(int(np.hypot(*(np.asarray(b) - a)[[0, 2]]) / .06), 1)
        q = a + (np.asarray(b) - a) * (np.arange(1, n + 1) / n)[:, None]
        return bool((self.touch(q, hard=False)[0] < -girth).all())

    def top(self, u, d):
        """The height of the highest solid thing at (u, d behind the glass), and its slope along +u and along +d."""
        def one(u, d):
            ys = np.linspace(self.wl + .5, self.wl - .4, 451)
            dep = self.touch(np.stack([np.full(451, u), ys, np.full(451, -d)], 1), hard=False)[0]
            k = int(np.argmax(dep > 0))
            return float(ys[k] + dep[k]) if dep[k] > 0 else float(ys[-1])
        return one(u, d), (one(u + .03, d) - one(u - .03, d)) / .06, (one(u, d + .03) - one(u, d - .03)) / .06


@fast
def _head_at(X, R, Li, yaw, pitch, out, pts):
    """The drawn neck's bend, the head's middle and its snout, in the world (terrarium_turtle.pose's neck, the same line): pts 3 x 3."""
    nx, ny, nz = np.sin(yaw) * np.cos(pitch), np.sin(pitch), -np.cos(yaw) * np.cos(pitch)
    ux, uy, uz = R[1, 0], R[1, 1], R[1, 2]                     # the world's up in the body's frame
    reach = .05 + out * NECK
    p1y, p1z = NECK_AT[1] + .005, NECK_AT[2] + .07 - (.07 + reach * .15)
    p3x, p3y, p3z = (nx * .8) * reach * .7, p1y + ny * .8 * reach * .7, p1z + (nz * .8 - .2) * reach * .7
    c = nx * ux + ny * uy + nz * uz
    hx, hy, hz = nx - .75 * c * ux, ny - .75 * c * uy, nz - .75 * c * uz
    m = max(np.sqrt(hx * hx + hy * hy + hz * hz), 1e-6)
    hx, hy, hz = hx / m, hy / m, hz / m
    p4x, p4y, p4z = p3x + (.6 * hx + .4 * nx) * .06, p3y + (.6 * hy + .4 * ny) * .06, p3z + (.6 * hz + .4 * nz) * .06
    for k in range(3):
        f = (0.0, .08, .17)[k]
        bx, by, bz = (p3x, p3y, p3z) if k == 0 else (p4x + hx * f, p4y + hy * f, p4z + hz * f)
        for c3 in range(3):
            pts[k, c3] = X[c3] + (R[c3, 0] * bx + R[c3, 1] * by + R[c3, 2] * bz) * Li


@fast
def _head_clear(dt, awake, X, R, L, sroom, geos, look, out, lift):
    """v2 (28 Dec): the head and neck as drawn are kept out of wood, ground, rock and other shells. Inside something, the head is lifted (lift[:, 0], added
    to its look's pitch) and, once lifted as far as it goes, the neck drawn in (lift[:, 1], taken off `out`); the lift is let down only as far as the head
    stays clear. Before, nothing kept the head out: 95 % of samples within 4 to 5 cm, the worst 13 cm inside the log or the bank (terrarium_contact)."""
    N = len(L)
    sC, sR, sRot = np.empty((N, 3)), np.empty((N, 3)), np.empty((N, 3, 3))
    for i in range(N):
        for c in range(3):
            sC[i, c] = X[i, c] + R[i, c, 1] * .045 * L[i]
            for d in range(3):
                sRot[i, c, d] = R[i, c, d]
        sR[i, 0], sR[i, 1], sR[i, 2] = .38 * L[i], .18 * L[i], .50 * L[i]
    pts = np.empty((3, 3))
    RAD = (.045, .065, .030)
    for i in range(N):
        if not awake[i]:
            continue
        geo = geos[0] if sroom[i] == 0 else geos[1]
        Li = L[i]
        for trial in range(2):                                    # 0: as it is now; 1: with the lift let down a little
            l0 = lift[i, 0] if trial == 0 else max(lift[i, 0] - .5 * dt, 0.0)
            l1 = lift[i, 1] if trial == 0 else max(lift[i, 1] - .4 * dt, 0.0)
            _head_at(X[i], R[i], Li, look[i, 0], min(look[i, 1] + l0, 1.2), max(out[i] - l1, .05), pts)
            deep = -1.0
            for k in range(3):
                d = _solid(pts[k, 0], pts[k, 1], pts[k, 2], geo, False, i, sC, sR, sRot, sroom)[0] + RAD[k] * Li
                deep = max(deep, d)
            if trial == 0 and deep > 0:
                rate = 3.0 * min(deep / (.02 * Li), 1.0) * dt
                if look[i, 1] + lift[i, 0] < 1.15:
                    lift[i, 0] += rate
                else:
                    lift[i, 1] = min(lift[i, 1] + rate * .5, .7)
                break
            if trial == 1 and deep <= -.004 * Li:
                lift[i, 0], lift[i, 1] = l0, l1


# ---------------------------------------------------------------------------------------------------------------- what a turtle wants

ASKS = ("go", "turn", "side", "lie", "pitch", "air", "out", "yaw", "nod", "rears", "swims", "down", "loose")
THINK = 6                                      # ticks between two thoughts
STEPS = 6                                      # steps a tick of a sixtieth of a second: the legs' springs and the shell's knocks need them


class Mind:
    """One turtle's urges and reflexes. It decides what the legs, neck and lungs do (`ask`); never where the shell goes. `u`: the scene file's urges."""

    WORDS = {"roam": "swims", "breathe": "breathes", "rest": "rests", "bask": "hauls out", "lie": "basks", "leave": "goes in"}

    def __init__(self, i, urge, rng, pool: Pool, basks: dict, shell, u: dict, notes: list):
        self.i, self.urge, self.rng, self.pool, self.basks, self.L, self.u, self.notes = i, urge, rng, pool, basks, shell, u, notes
        wood = basks.get("on", "wood") == "wood"
        self.wood = wood
        self.line_up = None if "line_up" not in basks else pool.enclosure.at(basks["line_up"])
        self.goal, self.lined, self.since = None, False, 0.0
        self.t, self.debt, self.limit, self.until = 0.0, 0.0, rng.uniform(2.5, 5.5), 0.0
        self.work, self.worked, self.heaving, self.rested = 0.0, 0.0, True, 0.0
        self.next_look, self.gaze, self.nod = rng.uniform(1, 6), np.array([0.0, .3]), np.zeros(2)
        self.breath, self.hang = rng.uniform(*u["breathe"]["every_s"]), 0.0
        self.stuck, self.tried, self.aground, self.nosed = 0.0, 0.0, 0.0, 0.0
        self.cold, self.cools = rng.uniform(0, .8), self.draw(u["bask"]["swim_s"])          # 0 just in .. 1 it wants the lamp; how long that takes
        self.warm, self.warms = 0.0, self.draw(u["bask"]["warm_s"])                         # 0 just out .. 1 it has had enough
        self.sleepy = self.draw(u["rest"]["every_s"])
        self.shy = 0.0                                                                     # seconds of fright left
        self.mark, self.marked, self.free, self.veer, self.other, self.over = None, 0.0, -1.0, -1.0, None, 0.0
        self.spot = None                                                                   # where it means to lie
        self.ask = dict.fromkeys(ASKS, 0.0)
        self.ask["out"], self.ask["nod"] = .6, .2
        self.night = 0.0

    def draw(self, r) -> float:
        return float(self.rng.uniform(*r))

    # -- places

    def somewhere(self, X, via=None):
        """A place in the pool deep enough to swim, that it can go straight to; with `via`, one from where it could go straight there."""
        p, rng, girth = self.pool, self.rng, .24 * self.L
        any_ = None
        for _ in range(40):
            u, d = rng.uniform(p.left + .5 * self.L, p.right - .5 * self.L), rng.uniform(.36 * self.L, p.back - .5 * self.L)
            deep = p.water(u, d)
            if deep < .45 * self.L:
                continue
            q = np.array([u, p.wl - rng.uniform(.16 * self.L, max(deep - .20 * self.L, .17 * self.L)), -d])
            if p.touch(q[None])[0][0] > -girth or np.hypot(u - X[0], -d - X[2]) < .7 * self.L:
                continue
            any_ = q
            if p.way(X, q, girth) and (via is None or p.way(q, via, girth)):
                return q
        return any_ if any_ is not None else np.array([X[0], p.wl - .2 * self.L, X[2]])

    def deepest(self, X):
        """The deeper water near it: where one that has run aground turns to."""
        best, at = -9.0, None
        for a in np.arange(12) * np.pi / 6:
            for r in (.25, .45):
                u, d = X[0] + r * np.sin(a), -X[2] + r * np.cos(a)
                if self.pool.left + .15 < u < self.pool.right - .15 and .12 < d < self.pool.back - .15:
                    s = min(self.pool.water(u, d), .2) - .1 * r
                    if s > best:
                        best, at = s, (u, d)
        return X.copy() if at is None else np.array([at[0], self.pool.wl - .3 * self.L, -at[1]])

    def warm_place(self, others):
        """Where to lie: of the places in the lamp's light a free one most often, the ones furthest from the water first, but they lie on one another too."""
        at = np.array(self.basks["places"], float)
        free = np.array([all(np.hypot(o[0] - u, -o[2] - d) > .8 * self.L for o in others) for u, d in at])
        w = np.where(free, 1.0, self.basks["taken"]) * np.linspace(1.0, 1.6, len(at))
        u, d = at[self.rng.choice(len(at), p=w / w.sum())]
        return np.array([u, self.pool.top(u, d)[0] + .1, -d])

    # -- changes of mind

    def begin(self, urge, X=None, others=()):
        self.urge, self.goal, self.stuck, self.since, self.lined = urge, None, 0.0, 0.0, False
        self.heaving, self.debt = True, 0.0
        if urge == "bask":
            self.spot, self.tried, self.patience = self.warm_place(others), 0.0, self.draw(self.u["bask"]["patience_s"])
            self.notes.append(("makes for the lamp", self.i))
        elif urge == "lie":
            self.warm, self.warms = 0.0, self.draw(self.u["bask"]["warm_s"])
            self.notes.append(("hauled out", self.i))
        elif urge == "leave":
            at = np.array(self.basks["in"], float)
            to = [np.array([u, self.pool.wl - .3 * self.L, -d]) for u, d in at]
            far = [self.rng.uniform(0, .25) + (0.0 if X is None else np.hypot(q[0] - X[0], q[2] - X[2]) + (0.0 if self.pool.way(X, q, .1 * self.L) else .4) + (1.0 if self._drop(X, q) else 0.0)) for q in to]
            self.goal, self.tried = to[int(np.argmin(far))], 0.0                       # the nearer one, and the one with nothing in between
            self.notes.append(("turns for the water", self.i))
        elif urge == "rest":
            self.hang = self.draw(self.u["rest"]["for_s"])
        elif urge == "breathe":
            self.hang = self.draw(self.u["breathe"]["for_s"])

    def _drop(self, X, q) -> bool:
        """Is there a steep way down above the water, on the straight way from X to q (a log's round flank, a bank's edge)? It sees it, and does not go that way
        while another is open (world round 4: from high on the log it made for the water off the log's side, went down the flank sideways, rolled and lay on its
        back on the bank). Measured there: that way falls at .65 to .93 while 5 to 8 cm above the water; the way along the log at .16, steep only into the water."""
        if X[1] < self.pool.wl:
            return False
        way = (q - X)[[0, 2]]
        way = way / max(float(np.hypot(*way)), 1e-6)
        for s in np.linspace(0.0, 1.0, 21):
            p = X + (q - X) * s
            h, su, sd = self.pool.top(p[0], -p[2])
            if h > self.pool.wl + .02 and su * way[0] - sd * way[1] < -.6:
                return True
            if h > self.pool.wl + .04 and abs(su * way[1] + sd * way[0]) > CROSS_SLOPE:      # nor slantwise across a steep flank: there it walks heeled over
                return True                                                                    # (v2: from high on the tilted log it went down the front of it so, and fell)
        return False

    def fright(self, s=6.0):
        self.shy = s
        if self.urge in ("lie", "bask"):
            self.begin("leave", self.X)

    def think(self, dt, X, yaw, pitch, roll, rate, xi, under, held, effort, wall, others):
        """`others`: the places of the other turtles in its tank. `rate`: how fast it turns to its left, as it feels it."""
        self.t += dt
        self.X, lost = X.copy(), False
        u, rng, wl, L, pool = self.u, self.rng, self.pool.wl, self.L, self.pool
        fwd = np.array([np.sin(yaw), 0, -np.cos(yaw)])
        afloat = under > .6 and held < 2
        self.breath -= dt
        self.shy = max(self.shy - dt, 0.0)
        want_pitch, air, go, turn, side, lie, swims, down = 0.0, -FLOAT, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0
        near = [o for o in others if np.hypot(o[0] - X[0], o[2] - X[2]) < .7]
        # -- its warmth
        if self.urge in ("lie",):
            self.warm += dt / self.warms * (1 + 3 * self.night)                             # the lamp goes out at night
        elif under > .3:
            follows = any(o[1] > wl + .02 and np.hypot(o[0] - X[0], o[2] - X[2]) < .6 for o in others)      # one hauled out close by
            self.cold += dt / self.cools * (1.0 + u["bask"]["follows"] * follows) * (1 - self.night)
        if self.urge in ("roam", "rest"):
            if self.breath < 0:
                self.begin("breathe")
            elif self.cold > 1 and self.urge == "roam":
                self.cold, self.cools = 0.0, self.draw(u["bask"]["swim_s"])
                self.begin("bask", X, others)
        # -- the urges, each its goal
        if self.urge == "roam":
            self.sleepy -= dt
            if self.sleepy < 0 and afloat:
                self.sleepy = self.draw(u["rest"]["every_s"])
                self.begin("rest")
            elif not afloat:                                      # it has run aground: back to deeper water
                self.aground += dt
                if self.aground > 1.0 and (self.goal is None or self.t > self.until):
                    self.goal, self.until = self.deepest(X), self.t + 6
            else:
                self.aground = 0.0
                self.nosed = self.nosed + dt if wall @ wall > .0004 else max(self.nosed - dt, 0.0)
                if self.goal is None or np.hypot(*(self.goal - X)[[0, 2]]) < .45 * L or self.t > self.until or self.nosed > self.patient:
                    self.goal, self.until = self.somewhere(X), self.t + self.draw(u["roam"]["for_s"])
                    self.nosed = 0.0
        elif self.urge == "breathe":
            self.goal = X + .3 * fwd
            self.goal[1] = wl + .05
            if X[1] > wl - .22 * L:
                self.hang -= dt
                if self.hang < 0:
                    self.breath = self.draw(u["breathe"]["every_s"])
                    self.notes.append(("took a breath", self.i))
                    self.begin("roam")
        elif self.urge == "rest":
            self.hang -= dt
            if self.hang < 0:
                self.begin("roam")
        elif self.urge == "bask":
            self.tried += dt
            self.goal = self.spot
            lost = not afloat and not self.lined and under > .1 and self.line_up is not None and not pool.way(X, self.spot, .12 * L)      # aground somewhere with the way to the warm barred: back to the water
            if self.line_up is not None and (afloat or lost):
                # in the water it makes for the place it gets out at (a turtle knows its way out), and only from there for the warm: so after a fall it
                # swims round to the log's end again and does not nose along the log's side
                off = float(np.hypot(*(self.line_up - X)[[0, 2]]))
                self.since += dt
                if off < (.10 if self.wood else .16):
                    self.lined, self.since = True, 0.0
                elif self.lined and self.since > 14.0:
                    self.lined = False
                if not self.lined:
                    self.goal = self.line_up
                    if not pool.way(X, self.line_up, .2 * L):     # something stands between: round it
                        if self.t > self.until or self.via is None or np.hypot(*(self.via - X)[[0, 2]]) < .5 * L:
                            self.via, self.until = self.somewhere(X, self.line_up), self.t + 8
                        self.goal = self.via
            far = float(np.hypot(*(self.spot - X)[[0, 2]]))
            self.stuck = self.stuck + dt if under < .05 and self.mark is not None and np.linalg.norm(X - self.mark) < .04 else 0.0
            self.steep = self.steep + dt if abs(pitch) > .6 and under < .1 else 0.0
            wide = .07 if self.wood else .14 if abs(pitch) < .35 else 0.0                    # on open sand any dry level place in the lamp's warmth will do
            if under < (.03 if self.wood else .12) and abs(roll) < .5 and (far < wide or (self.stuck > 11.0 and far < .30)):    # warm enough, or nearly there and no nearer to be got: it lies where it is
                self.begin("lie")
            elif not self.wood and self.steep > 3.0 and self.t > self.veer:                 # it has gone up the rocks behind the beach: no place to lie. Down again, backwards, and round
                self.steep, self.spot = 0.0, self.warm_place(others)
                self.backs, self.veer = self.t + rng.uniform(2.0, 3.5), self.t + rng.uniform(4, 6)
                self.other = X + .6 * np.array([-np.sin(yaw), 0, np.cos(yaw)])
                self.notes.append(("backs off the rocks", self.i))
            elif self.tried > self.patience and under > .3:                                  # it has had enough of trying: later
                self.cold = self.rng.uniform(.3, .7)
                self.notes.append(("gave up", self.i))
                self.begin("roam")
        elif self.urge == "lie":
            self.tilted = self.tilted + dt if abs(roll) > .6 else 0.0
            if self.warm > 1 or under > .5:
                self.begin("leave", X)
            elif self.tilted > 5:                                 # it lies on its edge: not here
                self.tilted = 0.0
                self.begin("bask", X, others)
        elif self.urge == "leave":
            self.tried += dt
            if under > .9 or (under > .7 and pool.water(X[0], -X[2]) > .42 * L):
                self.notes.append(("went in", self.i))
                self.cold, self.cools, self.breath = 0.0, self.draw(u["bask"]["swim_s"]), self.draw(u["breathe"]["every_s"])
                self.begin("roam")
            elif self.tried > 100:                                # no way in there: another
                self.begin("leave")
        # -- it gets nowhere, or lies on its edge between two things: it lets go of everything and kicks, and tries another way for a while
        busy = self.urge in ("roam", "bask", "leave") and self.goal is not None
        if self.mark is None or not busy or np.linalg.norm(X - self.mark) > .04:
            self.mark, self.marked = X.copy(), self.t
            if self.t > self.veer:
                self.nowhere = 0
        self.over = self.over + dt if abs(roll) > .9 and under > .3 else 0.0
        if busy and self.t > self.veer and (self.t - self.marked > (18.0 if self.urge == "bask" and under < .9 else 7.0) or self.over > 2.0):
            self.free, self.veer, self.over = self.t + rng.uniform(.8, 2.0), self.t + rng.uniform(4, 9), 0.0
            self.backs = self.free + rng.uniform(1.5, 4.0) if wall @ wall > .0016 or self.nowhere > 1 else 0.0      # it backs out first
            self.nowhere += 1
            self.mark, self.marked, self.lined, self.since = X.copy(), self.t, False, 0.0
            if under > .3:
                self.other = self.deepest(X)
            else:
                a = yaw + rng.choice([-1, 1]) * rng.uniform(.8, 2.4)
                self.other = X + .5 * np.array([np.sin(a), 0, -np.cos(a)])
            self.notes.append(("kicks free", self.i))
        # -- how it goes about it
        goal = self.goal if self.t > self.veer or not busy else self.other
        if self.urge == "lie":
            lie = 1.0
        elif self.urge == "rest":
            air = FLOAT * .8                                      # it lets itself down on the bottom, and draws its legs in
            swims = 1.0
            lie = .25
        elif goal is not None:
            to = goal - X
            flat = float(np.hypot(to[0], to[2]))
            err = wrap(np.arctan2(to[0], -to[2]) - yaw)
            turn = clip(1.6 * err - .5 * rate, -1, 1)
            if afloat:
                swims = 1.0
                level = min(goal[1], wl - .16 * L)
                aside = 0.0
                for o in near:                                    # another in its way: past it on the side it already lies to, and under or over
                    d = o - X
                    ahead, across = d @ fwd, d[0] * np.cos(yaw) + d[2] * np.sin(yaw)
                    if 0 < ahead < 1.6 * L and abs(across) < .8 * L and abs(d[1]) < .4 * L:
                        aside -= np.copysign(.8, across) * (1 - ahead / (1.6 * L))
                        if self.urge != "breathe":                # (one that needs air goes round it, not under: v2, one waited under another at the
                            level = max(min(level - np.copysign(.10, d[1]), wl - .16 * L), wl - pool.water(X[0], -X[2]) + .2 * L)     # surface for two minutes)
                if self.urge == "roam":                           # the bottom coming up ahead of it: toward the deeper side
                    ahead = [pool.water(X[0] + .9 * L * np.sin(yaw + a), -X[2] + .9 * L * np.cos(yaw + a)) for a in (-.6, 0.0, .6)]
                    if ahead[1] < .42 * L:
                        aside += .9 if ahead[2] > ahead[0] else -.9
                        self.until = min(self.until, self.t + 2.5)
                turn = clip(turn + aside, -1, 1)
                air = clip(.04 * np.tanh((X[1] - level) / .06) + .12 * xi[1], -FLOAT, FLOAT)          # rise or sink by the air it holds
                want_pitch = clip(np.arctan2(level - X[1], max(flat, .25)), -.5, .5)
                go = (.8 if flat > .3 else .5) * (u["roam"]["ease"] if self.urge == "roam" else 1.0)
                if self.urge == "breathe":
                    go, turn = (.25 if X[1] < wl - .3 * L else 0.0), clip(aside, -1, 1)
                if self.shy > 0:
                    go = 1.0
                self.heaving, self.debt = True, max(self.debt - dt, 0.0)
            elif self.urge in ("leave", "roam") or lost:          # out of the water, or half: for the water, straight, whatever leans
                off = float(to @ self.right) / max(flat, .15)
                side = clip(1.5 * off, -.8, .8)
                if self.wood and under < .3:                      # turning round on a log it keeps to the top, as it does going up (world round 4: it turned on the spot,
                    turn = clip(turn + clip(1.2 * roll, -.5, .5), -1, 1)       # crept off the log's low side and fell on its back)
                    side = clip(side + 1.5 * roll, -.8, .8)
                down = 1.0
                go = 1.0 if self._breath_back(dt, effort, .12 if self.shy <= 0 else 0.0) else 0.0           # v2: going in costs it little (downhill, level): it walks to the edge and slides in, seldom stopping (films: seconds, not a minute)
            else:
                turn = clip(turn + clip(1.2 * roll, -.5, .5), -1, 1)                                   # toward the side that is higher: so it keeps to the top of a log
                off = float(to @ self.right) / max(float(np.linalg.norm(to)), .15)                    # how far to its side the warm place lies: felt by the shell,
                side = clip(1.5 * roll + 3.0 * off, -.8, .8)                                           # since its heading says little when it hangs nose up
                go = 1.0 if self._breath_back(dt, effort) else 0.0
        rears = goal is not None and self.urge == "bask" and under > .45 and wall @ wall > .0016 and goal[1] > X[1] + .03
        if rears:                                                 # its nose is stopped by what it wants to be on top of: it rears up against it
            want_pitch = .9
        # -- the neck: out toward where it is going when it works; when still, it looks round now and then, quickly, and holds
        if go > .1:
            out = 1.0
            look = np.array([clip(.6 * turn, -.6, .6), .25 - .35 * pitch if afloat else .45 - .9 * pitch]) + self.nod      # out of the water it carries its head by the world's level, over what it climbs
            if not afloat:                                        # a heave goes through the neck: the head dips and drives forward as the legs pull, and comes up as they let go
                pull = clip(effort / 1.4, 0, 1)
                out, look = .84 + .16 * pull, look + np.array([0.0, .14 - .30 * pull])
            self.next_look = min(self.next_look, self.t + 4)
            if self.t > self.next_look:
                self.nod, self.next_look = rng.uniform((-.35, -.15), (.35, .12)), self.t + rng.uniform(1.2, 4)
        else:
            out = .9 if (self.urge in ("lie", "breathe") or not afloat) else .55
            busy = self.urge in ("bask", "leave") and not afloat      # getting its breath back on a climb it looks about more, and draws its neck in
            if self.t > self.next_look:
                self.gaze = np.array([rng.uniform(-.75, .75), rng.uniform(.05, .55) + (.25 if self.urge == "lie" else 0.0)])          # basking it holds its head up, the neck raised (the film)
                self.next_look = self.t + self.draw(u["look"]["every_s"]) * (.25 if busy else 1.0)
                self.stretch = rng.uniform(.45, .95) if busy else rng.uniform(.75, 1.0)
            if self.urge in ("lie", "breathe") or not afloat:
                out = self.stretch
            look = np.array([self.gaze[0], self.gaze[1] + (0.0 if afloat else .1 - .9 * pitch)])
        if self.shy > 0 and self.urge != "leave" and not afloat:
            out = .25
        if self.t < self.free and under > .3:                     # kicking itself free it fills its lungs: afloat, a turtle rights itself
            air = FLOAT
        a = self.ask
        a["go"], a["turn"], a["side"], a["lie"], a["pitch"], a["air"], a["out"] = go, turn, side, lie, want_pitch, air, out
        # swimming, it takes hold of nothing: only where it means to climb out, or where it is aground
        rows = under > .5 and (self.urge in ("roam", "breathe") or (self.urge == "bask" and not self.lined)) and pool.water(X[0], -X[2]) > .40 * L
        a["yaw"], a["nod"], a["rears"], a["swims"], a["down"], a["loose"] = clip(look[0], -.9, .9), clip(look[1], -.8, .7), float(rears), swims, down, 1.0 if self.t < self.free or rows or (self.flipped > 5 and self.flipped % 5 > 2) else -1.0 if self.t < self.backs and under < .6 and go > .1 else 0.0

    patient, via, X, right, patience, stretch, backs, nowhere, tilted, steep, flipped = 1.5, None, None, np.array([1.0, 0, 0]), 90.0, .9, 0.0, 0, 0.0, 0.0, 0.0

    def _breath_back(self, dt, effort, share=1.0) -> bool:
        """Is it heaving? Effort is paid for: the legs' pull as a share of its weight runs up a debt; at its limit it holds still and gets its breath back."""
        if self.heaving:
            self.debt += effort * dt * share
            self.work += effort * dt
            self.worked += dt
            if self.debt > self.limit:
                self.heaving = False
                self.rested = self.t + clip(self.rng.lognormal(np.log(2.2), .75), .8, 20.0) * clip(self.work / max(self.worked, 1e-6), .3, 1)
        elif self.t > self.rested:
            self.heaving, self.debt, self.limit, self.work, self.worked = True, 0.0, self.rng.uniform(2.5, 5.5), 0.0, 0.0
        return self.heaving


# ---------------------------------------------------------------------------------------------------------------- all of them

@fast
def _nerves(dt, awake, ask, now, R, xi, under, rates, look, spread_lie):
    """What each asks of its body, eased in as nerves and muscle do, and what it feels of itself: its turning a tenth of a second late."""
    GO, TURN, SIDE, LIE, PITCH, AIR, OUT, YAW, NOD, REARS, SWIMS = range(11)
    for i in range(ask.shape[0]):
        a, s = ask[i], now[i]
        q = min(dt / .25, 1.0)
        s[GO] += (a[GO] - s[GO]) * q
        s[TURN] += (a[TURN] - s[TURN]) * q
        s[SIDE] += (a[SIDE] - s[SIDE]) * q
        s[LIE] += min(max(a[LIE] - s[LIE], -dt / .8), dt / 2.5)
        s[AIR] += min(max(a[AIR] - s[AIR], -dt * .03), dt * .03)
        s[OUT] += min(max((a[OUT] - s[OUT]) * min(dt / .6, 1.0), -dt * 1.2), dt * 1.2)
        for c in range(2):
            w = min(max((a[YAW + c] - look[i, c]) * min(dt / .12, 1.0), -dt * 2.5), dt * 2.5)
            look[i, c] += w
        k = min(dt / .1, 1.0)
        for c in range(3):
            v = R[i, 0, c] * xi[i, 3] + R[i, 1, c] * xi[i, 4] + R[i, 2, c] * xi[i, 5]
            rates[i, c] += (v - rates[i, c]) * k
        pitch = np.arcsin(min(max(-R[i, 1, 2], -1.0), 1.0))
        if a[SWIMS] > .5 or a[REARS] > .5:                         # in the water it holds its pitch by its feet and by where it keeps the air in its lungs
            s[PITCH] = min(max(1.5 * (a[PITCH] - pitch), -.5), .5)                                                                # tilt
            s[SWIMS] = min(max(.030 * a[PITCH] + .05 * (a[PITCH] - pitch) - .012 * rates[i, 0], -.022), .022)                      # couple
        else:
            s[PITCH] = s[SWIMS] = 0.0


@fast
def _float(awake, under, air, couple, weight, L, effort, mean, sink, righting, push):
    """The air in its lungs (rise or sink, nose up or down), and what turns a floating shell upright. `mean` gathers the legs' effort over the tick."""
    for i in range(len(L)):
        mean[i] += effort[i] / STEPS
        on = under[i] if awake[i] else 0.0
        sink[i] = air[i] * weight[i] * on
        righting[i] = weight[i] * METACENTRE * L[i] * on
        lift = couple[i] * weight[i] / (STA[-1] - STA[0]) if awake[i] else 0.0
        push[i * PER, 1] += lift
        push[i * PER + N_STA - 1, 1] -= lift


STATE = ("state", "ph", "q", "spread", "az", "a", "H", "nH", "on", "who", "ru", "q0", "tense", "load", "slip", "stall", "done", "feelin", "anchor", "has", "under",
         "effort", "grounded", "pull", "alone", "why", "wall", "going", "rock")
KNOBS = ("FEEL_UP", "FEEL_TOP", "V_REACH", "V_HOLD", "TURN_RATE", "STALL", "LONE")
KIND = ("bed", "wood", "rock", "glass", "turtle")


class Turtles:
    """Every turtle of both enclosures: one swim.Pieces, one swim.Swim. `begins`: for each (u, h above the waterline or None: on top of what is there,
    d, yaw in degrees, urge). `tick()`: a sixtieth of a second."""

    def __init__(self, pools: list[Pool], basks: list[dict], room, L, begins, urges: dict, seed=0, wet=None, **knobs):
        self.pools, self.room, self.L = pools, np.asarray(room, np.int64), np.asarray(L, float)
        self.wl = pools[0].wl
        n = self.n = len(self.L)
        self.K = np.array([knobs.get(k, globals()[k]) for k in KNOBS], float)
        p = self.p = W.Pieces(np.repeat(np.arange(n), PER))
        self._numbers()
        self.notes: list = []
        rng = np.random.default_rng([seed, 21])
        X, R = np.zeros((n, 3)), np.zeros((n, 3, 3))
        self.minds = []
        for i, (u, h, d, yaw, urge) in enumerate(begins):
            pool, yaw = pools[self.room[i]], np.radians(yaw)
            if h is None:                                         # it lies already, on whatever is there
                y, su, sd = pool.top(u, d)
                pitch = np.arctan(su * np.sin(yaw) + sd * np.cos(yaw))
                R[i], X[i] = yawed(yaw, pitch), (u, y + (.139 * np.cos(pitch) + .004) * self.L[i], -d)
            else:
                R[i], X[i] = yawed(yaw), (u, self.wl + h, -d)
            self.minds.append(Mind(i, urge, np.random.default_rng([seed, 22, i]), pool, basks[self.room[i]], self.L[i], urges, self.notes))
            if urge == "lie":
                self.minds[-1].warm = self.minds[-1].rng.uniform(0, .9)
            elif urge == "bask":
                self.minds[-1].begin("bask", X[i])
        self.notes.clear()
        self.swim = W.Swim(p, X, R, sink=np.zeros(n), righting=np.zeros(n))
        z4, z43 = (n, 4), (n, 4, 3)
        self.s = {k: np.zeros(z4) for k in ("spread", "az", "ru", "tense", "load", "slip", "stall", "done", "alone")}
        self.s.update({k: np.zeros(z43) for k in ("q", "a", "H", "nH", "q0", "pull")})
        self.s.update(state=np.zeros(z4, np.int64), on=np.zeros(z4, np.int64), who=np.full(z4, -1, np.int64), ph=np.tile([0.0, .5, .5, 0.0], (n, 1)) + rng.uniform(0, .2, (n, 1)),
                      feelin=np.zeros(n), anchor=np.zeros((n, len(TOUCH), 3)), has=np.zeros((n, len(TOUCH)), bool), under=np.array([0.0 if b[1] is None else 1.0 for b in begins]), effort=np.zeros(n), why=np.zeros((n, 5), np.int64),
                      wall=np.zeros((n, 3)), going=np.zeros((n, 3)), grounded=np.zeros(n, np.int64), rock=np.zeros(n))
        self.s["q"][:] = (HIP + np.stack([SIDE * .8, 0 * SIDE - .3, 0 * SIDE], 1) * LEG[:, None])[None] * self.L[:, None, None]
        laid = np.radians([[74.0, -40.0], [74.0, -40.0], [138.0, -32.0], [138.0, -32.0]])       # one that begins lying begins with its legs laid as `_live` lays them (mend, 25 Dec:
        ext = np.array([.74, .74, .86, .86]) * LEG                                              # its feet began a third of a leg under the hip, in the wood, and eased out over seconds)
        for i, m in enumerate(self.minds):
            if m.urge == "lie":
                th, el = laid[:, 0], laid[:, 1]
                self.s["q"][i] = (HIP + np.stack([SIDE * np.sin(th) * np.cos(el), np.sin(el), -np.cos(th) * np.cos(el)], 1) * ext[:, None]) * self.L[i]
        self.firm, self.sole, self.ankle = np.zeros(z4), np.zeros(z43), self.s["q"].copy()
        self.toe, self.palm = np.tile([0.0, -.3, -1.0], (n, 4, 1)), np.tile([0.0, -1.0, 0.0], (n, 4, 1))
        self.push, self.wets = np.zeros((n * PER, 3)), np.ones(n * PER)
        self.met, self.deepest, self.shoved = np.zeros((n, 5), np.int64), np.zeros((n, 5)), np.zeros(n)
        self.touching, self.apart, self.touches = np.zeros((n, 5), bool), np.full((n, 5), 9.0), np.zeros((n, 5), np.int64)
        self.ask, self.nerve, self.rates, self.look = np.zeros((n, len(ASKS))), np.zeros((n, len(ASKS))), np.zeros((n, 3)), np.tile([0.0, .2], (n, 1))
        self.lift = np.zeros((n, 2))                                    # v2: the head lifted, the neck drawn in, to keep them out of things (_head_clear)
        for i, m in enumerate(self.minds):
            self.nerve[i, ASKS.index("lie")], self.nerve[i, ASKS.index("out")], self.nerve[i, ASKS.index("air")] = m.urge == "lie", .6, 0.0 if m.urge == "lie" else -FLOAT
        self.awake, self.quiet = np.ones(n, np.int64), np.zeros(n)
        self.had = np.zeros((n * PER, 3))
        self.t, self.k, self.mean = 0.0, 0, np.zeros(n)
        self.wet = np.array([0.0 if m.urge == "lie" else 1.0 for m in self.minds]) if wet is None else np.array(wet, float)
        self.dries = float(urges.get("dries_s", 400.0))
        self.dice = np.random.default_rng([seed, 23])
        self.lids, self.shuts, self.opens = np.zeros(n), self.dice.uniform(2, 15, n), np.zeros(n)          # how far its eyes are shut 0..1; when it shuts them next, and opens them again
        geos, s = tuple(q.geo for q in self.pools), self.s                                     # the drawn feet as they lie at the start, not eased in from nowhere
        _feet(1.0, self.awake, self.swim.X, self.swim.R, self.L, self.room, geos, s["state"], s["q"], s["az"], s["nH"], self.firm, self.sole, self.ankle, self.toe, self.palm)

    def _numbers(self):
        """What each piece weighs and how it meets the water, all of it under (N_STA stations of the shell, the head, four feet, the stand-ins: nothing)."""
        n, L, p = self.n, self.L[:, None], self.p
        k = {f: np.zeros((n, PER)) for f in ("mu", "mn", "mb", "kn", "kb", "kt", "sn", "sb", "kroll")}
        s = slice(0, N_STA)
        ds, wide, tall = STA_DS * L, STA_WIDE[None] * L, STA_TALL[None] * L
        body = RHO * FULL * wide * tall * ds
        k["mu"][:, s] = body
        k["mn"][:, s] = RHO * np.pi / 4 * tall ** 2 * ds
        k["mb"][:, s] = ROUND * RHO * np.pi / 4 * wide ** 2 * ds
        k["kn"][:, s] = .5 * RHO * CROSS * tall * ds
        k["kb"][:, s] = .5 * RHO * CROSS * wide * ds
        k["kt"][:, s] = .5 * RHO * BLUNT * np.pi / 4 * (wide * tall).max(1, keepdims=True) / N_STA
        lost = lambda m: np.concatenate([np.maximum(m[:, :-1] - m[:, 1:], 0), m[:, -1:]], 1)      # noqa: E731
        k["sb"][:, s] = lost(ROUND * RHO * np.pi / 4 * wide ** 2)
        k["sn"][:, s] = lost(RHO * np.pi / 4 * tall ** 2)
        k["kroll"][:, s] = ROLL_DRAG * .5 * RHO * CROSS * wide ** 4 / 32 * ds
        roll_body, roll_water = np.zeros((n, PER)), np.zeros((n, PER))
        roll_body[:, s] = body * (wide ** 2 + tall ** 2) / 16
        roll_water[:, s] = RHO * np.pi / 128 * (wide ** 2 - tall ** 2) ** 2 * ds
        hl, hh, hw = (NECK * .6 + HEAD) * self.L, .09 * self.L, .11 * self.L                        # the head and neck: a small plate both ways
        h = HEAD_AT
        k["mu"][:, h] = RHO * .8 * hl * hh * hw
        k["mn"][:, h], k["mb"][:, h] = RHO * np.pi / 4 * hh ** 2 * hl, RHO * np.pi / 4 * hw ** 2 * hl
        k["kn"][:, h], k["kb"][:, h] = .5 * RHO * 1.1 * hl * hh, .5 * RHO * 1.1 * hl * hw
        f = slice(FEET, FEET + 4)                                                                   # the feet: plates, broadside in the sweep
        area = FOOT_AREA[None] * L ** 2
        k["mu"][:, f] = RHO * area * .05 * L
        k["mn"][:, f] = RHO * np.pi / 4 * area * .12 * L
        k["kn"][:, f], k["kb"][:, f], k["kt"][:, f] = .5 * RHO * 1.2 * area, .5 * RHO * .12 * area, .5 * RHO * .05 * area
        self.base = np.stack([k[f].ravel() for f in ("mu", "mn", "mb", "kn", "kb", "kt", "sn", "sb", "kroll")], 1)
        self.roll_body, self.roll_water = roll_body.ravel(), roll_water.ravel()
        p.mu[:] = self.base[:, 0]
        self.weight = k["mu"].sum(1) * W.G

    def set_night(self, level: float):
        for m in self.minds:
            m.night = float(level)

    def _think(self, i, dt):
        sw, s, m = self.swim, self.s, self.minds[i]
        R, X = sw.R[i], sw.X[i]
        yaw, pitch, roll = np.arctan2(-R[0, 2], R[2, 2]), np.arcsin(clip(-R[1, 2], -1, 1)), np.arcsin(clip(R[1, 0], -1, 1))
        m.right = R[:, 0].copy()                                  # a copy: a view of the shell's axes is not brought back as one by pickle (kept.py)
        m.flipped = m.flipped + dt if R[1, 1] < .2 and s["under"][i] < .7 else 0.0
        others = [sw.X[j] for j in range(self.n) if j != i and self.room[j] == self.room[i]]
        m.think(dt, X, yaw, pitch, roll, -self.rates[i, 1], sw.xi[i], s["under"][i], int((s["state"][i] == HOLD).sum()), self.mean[i], s["wall"][i], others)
        self.ask[i] = [m.ask[k] for k in ASKS]

    def tick(self, dt=1 / 60):
        sw, s, p = self.swim, self.s, self.p
        self.k += 1
        for i in range(self.n):
            every = THINK if self.awake[i] else 4 * THINK
            if (self.k + i) % every == 0:
                self._think(i, every * dt)
        _nerves(dt, self.awake, self.ask, self.nerve, sw.R, sw.xi, s["under"], self.rates, self.look, s["spread"])
        go, turn, side, lie, tilt, air, out, _, _, _, couple = self.nerve[:, :11].T.copy()
        down, loose = self.ask[:, 11].copy(), self.ask[:, 12].copy()
        # one that lies at rest and wants nothing is left as it is, until it wants something or is pushed
        still = (go < .02) & (self.ask[:, 0] < .02) & ((np.abs(lie - self.ask[:, 3]) < .01)) & (np.abs(sw.xi).max(1) < .004) & (s["grounded"] >= 2) & (self.met[:, 4] == 0) & (self.shoved < np.where(self.awake, 1.4, .25))      # (while it is worked out, `shoved` has the ground's push in it)
        fast = np.abs(sw.xi).max(1) > .012                        # nor while another moves within reach: left asleep it would feel nothing, and wake with the other's rim 9 cm inside it
        gap = np.linalg.norm(sw.X[:, None] - sw.X[None], axis=2) - .58 * (self.L[:, None] + self.L[None])
        still &= ~((gap < 0) & fast[None] & (self.room[:, None] == self.room[None]) & ~np.eye(self.n, dtype=bool)).any(1)
        self.quiet = np.where(still, self.quiet + dt, 0.0)
        rests = (self.quiet > .5) & (s["state"] != REACH).all(1)
        if (new := rests & (self.awake == 1)).any():
            sw.xi[new] = 0.0
            if sw.Pi is not None:
                sw.Pi[new] = 0.0
        self.awake[:] = ~rests
        self.met[:] = 0
        h = dt / STEPS
        self.mean[:] = 0.0
        geos, state = tuple(q.geo for q in self.pools), [s[k] for k in STATE]
        for _ in range(STEPS):
            _live(self.awake, h, self.t, self.wl, sw.X, sw.R, sw.xi, self.L, self.weight, self.room, geos, self.K,
                  go, turn, side, tilt, lie, down, loose, self.look, out, *state, self.base, p.r, p.t, p.n, p.b, p.mn, p.mb, p.kn, p.kb, p.kt, p.sn, p.sb, p.kroll, p.iroll,
                  self.roll_body, self.roll_water, self.wets, self.push, self.met, self.deepest, self.shoved)
            _float(self.awake, s["under"], air, couple, self.weight, self.L, s["effort"], self.mean, sw.sink, sw.righting, self.push)
            if sw.Pi is not None:
                _sheds(sw.R, sw.xi, sw.Pi, p.r, p.t, p.n, p.b, p.mn, p.mb, p.iroll, self.had)
            sw.step(h, push=self.push)
            self.t += h
        _feet(dt, self.awake, sw.X, sw.R, self.L, self.room, geos, s["state"], s["q"], s["az"], s["nH"], self.firm, self.sole, self.ankle, self.toe, self.palm)
        if getattr(self, "lift", None) is None:                     # a world kept from before v2
            self.lift = np.zeros((self.n, 2))
        _head_clear(dt, self.awake, sw.X, sw.R, self.L, self.room, geos, self.look, self.nerve[:, ASKS.index("out")].copy(), self.lift)
        now = self.met > 0
        self.touches += now & ~self.touching & (self.apart > .5)
        self.apart = np.where(now, 0.0, self.apart + dt)
        self.touching = now
        self.wet += np.where(s["under"] > .5, (1 - self.wet) * min(dt / .3, 1), -dt / self.dries)
        np.clip(self.wet, 0, 1, out=self.wet)
        self._blink(dt)

    def _blink(self, dt):
        """A blink every ten seconds or so; one that lies in the warm also dozes, eyes shut for a while."""
        for i in np.flatnonzero(self.t > self.shuts):
            doze = self.minds[i].urge == "lie" and self.dice.uniform() < .25
            self.opens[i] = self.t + (self.dice.uniform(4, 20) if doze else self.dice.uniform(.12, .3))
            self.shuts[i] = self.opens[i] + self.dice.uniform(3, 18)
        shut = self.t < self.opens
        self.lids += np.clip(shut - self.lids, -dt / .16, dt / .12)

    def frame(self) -> dict:
        """What a picture needs of this moment beyond the places."""
        s = self.s
        return {"foot": s["q"].copy(), "az": s["az"].copy(), "ankle": self.ankle.copy(), "toe": self.toe.copy(), "palm": self.palm.copy(), "spread": s["spread"].copy(), "out": np.maximum(self.nerve[:, ASKS.index("out")] - (self.lift[:, 1] if getattr(self, "lift", None) is not None else 0.0), .05), "lids": self.lids.copy(),
                "look": self.look + np.stack([0 * self.lift[:, 0], self.lift[:, 0]], 1) if getattr(self, "lift", None) is not None else self.look.copy()}

    @property
    def doing(self) -> list[str]:
        return [m.urge for m in self.minds]
