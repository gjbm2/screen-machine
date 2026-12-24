"""The kelp forest's animals as bodies that move only by what they do to the water (aquarium/service/world/swim.py, imported, not copied):
one Pieces and one Swim for the whole cast.

A fish of this forest has two ways to push on the water, and both are here as moving pieces of its body:
- its tail: a wave down the spine (swim.Spine and swim.Motor, as the big tank's sharks), for a cruise, a dart, a flight;
- its side fins (this file's own adapter, `_row`): most of this cast hovers and creeps by ROWING: damselfish, surfperch, wrasses and a
  hanging rockfish hold their place, turn on the spot, back off and rise or sink on the pectoral fins alone, the tail still (the film's
  gliding fish: "tail nearly still"). A rowing fin is one piece each side: a plate on an arm from the fin's root, swept through the water
  broadside (the power stroke) and brought back edge on (the recovery). Which way the power stroke goes (aft, forward, down, up) and how
  hard each side rows is all the fish chooses; the water's answer to the two plates moves and turns it. The plate's drag is swim.py's own
  cross-flow term (`kn`), so nothing here adds a force.

What swim.py does not have, and is added through its `push` (docs/AQUARIUM_DAY.md allows that, and nothing else):
- the push of water that speeds up and slows down (a swell): swim.py's `water` is a current's velocity, and carries a body only by the
  water it must move sideways. A body that weighs nothing in water is also pushed by the pressure that pushes the water itself: its own
  mass times the water's acceleration, on every piece. With it a fish that does nothing goes to and fro with the swell exactly as the
  water beside it does, which is what a fish in a kelp forest is seen to do;
- the glass, the surface, the rock (bed, ledge top and face, boulders), the plants' stems and another animal's skin: springs on the pieces
  that are there, felt only when steering failed. On rock a body is also rubbed (friction), so a rockfish that sits is held by its weight.

Frames: swim.py's. A body's axes are the columns of R (right, up, tail); its nose is toward -z of the body. Every array handed to swim.py
is float64. Reflexes answer what the fish felt about a tenth of a second ago (swim.LAG; `ROW_LAG` here): aquarium/service/tests/test_kelp.py
measures that no control chatters.
"""
from __future__ import annotations

import math

import numpy as np
from numba import njit

from aquarium.service.world import swim as W

END = 0.84                    # of the length: where the tail fin begins
ROW_AT = 0.25                 # of the length from the snout: where the rowing fins are rooted
ROW_LAG = 0.09                # seconds, twice over: a fin's effort follows the wish this late, and no quicker than a stroke can change (a reflex must not chatter)
IDLE = 0.3                    # the effort with which a hovering fish fans its side fins to and fro, broadside both ways: no push, but never still
K_HEAD = 2.2                  # a second: how fast it wants to turn, per radian it is off its heading
K_U, K_Y, K_R = 3.0, 3.0, 3.0  # the side fins' effort per (speed short, of its rowing pace), (rise short), (turning short, of its turn)
LEVEL = 0.05                  # lengths: a fish that hovers holds itself level by small strokes of its back, belly and tail fins. Those fins are not pieces
                              # here: it is as if its buoyancy sat this far over its weight, which can turn it upright and cannot move it. On its
                              # tail or in a glide it lets that go (the body's own `upright`), and lies along its way
K_GO = 0.6                    # the side fins' effort that its rowing pace itself takes: what it knows it needs, before it feels itself short
FOLD, FOLD_AT = 1.35, 0.3     # radians a resting side fin lies back along the body; the effort at which it is held right out
START = 1.3                   # a fright: the tail's beat jumps at once to this much over its cruising rate, times the fright (a fast start)
STIFF = 20.0                  # radians a second: how hard a wall is, felt on every tick
CUSHION, TIP = .012, .03       # what it meets is felt this many metres before its skin; and the first and last piece reach this much further (lengths)
SKIN = 10.0                   # the same between two animals' skins: softer, it is felt only at each look round (the big tank's school: 10)
REACH = 0.04                  # metres: how near the rock one that sits there has hold of it
RUB = 4.0                     # a second: how fast rock stops what lies on it
GLASS = -0.10                 # metres: where the glass begins to press (the big tank's)


class Coarse(W.Spine):
    """swim.Spine with its middle line walked in 16 steps, not 64: a small fish's line, at a quarter of the cost (a hundred bodies a tick)."""
    GRID = np.linspace(0, 1, 17)


STATIONS = Coarse.GRID[::2]
NS = len(STATIONS)
PER = NS + 4                  # pieces a body: its stations, a pair of fixed fins (its wings: they keep its back up), a pair that rows


def outline(body: dict):
    """A fish's outline at STATIONS from the scene row's few numbers, all in body lengths: the silhouette's depth (fins and tail in), the
    body's width, the body's own height."""
    s = STATIONS
    deep, wide, fin, tail, stalk, widest = (float(body[k]) for k in ("deep", "wide", "fin", "tail", "stalk", "widest"))
    u, v = np.clip(s / widest, 0, 1), np.clip((s - widest) / (END - widest), 0, 1)
    rise, fall = (1 - (1 - u) ** 2) ** .75, np.cos(v * np.pi / 2) ** 1.3
    on_tail = s > END
    tall = np.where(s <= widest, deep * (.25 + .75 * rise), stalk + (deep - stalk) * fall)
    tall = np.where(on_tail, np.interp(s, [END, 1.0], [stalk, .02]), tall)
    width = np.where(s <= widest, wide * (.3 + .7 * rise), wide * (.12 + .88 * fall))
    width = np.where(on_tail, np.interp(s, [END, 1.0], [.12 * wide, .01]), width)
    depth = tall + fin * np.sin(np.pi * np.clip((s - .22) / (END - .22), 0, 1)) ** .5
    depth = np.where(on_tail, np.interp(s, [END, 1.0], [stalk, tail]), depth)
    return depth, width, tall


def fins(body: dict, row: dict | None):
    """The paired fins as swim.Spine takes them: (along, out, up, area, lift slope), in lengths. The first pair is fixed: its wings. The
    second is the pair that rows (its place here is the fin's root; `_row` moves the plate) or, for a body that does not row, a second
    fixed pair further back."""
    depth, width, tall = outline(body)
    at = lambda s, a: float(np.interp(s, STATIONS, a))                                  # noqa: E731
    wing = float(body.get("wing", (row or {}).get("area", .01) * .6))
    long = math.sqrt(2 * wing)
    first = (.40, at(.40, width) / 2 + .4 * long, -.25 * at(.40, tall), wing, 2.5)
    if row:
        return [first, (ROW_AT, at(ROW_AT, width) / 2, -.1 * at(ROW_AT, tall), float(row["area"]), 0.0)]
    return [first, (.62, at(.62, width) / 2 + .3 * long, -.3 * at(.62, tall), .4 * wing, 2.5)]


# --------------------------------------------------------------------------------------------------------------- the water

def sea(water: dict):
    """The scene's swell, eddies and tide as arrays for `_water` (the same water as the plants' own: aquarium/tools/kelp_motion.flow)."""
    wv = np.array([[a, 2 * np.pi / per, 2 * np.pi / long * np.cos(np.radians(deg)), -2 * np.pi / long * np.sin(np.radians(deg)), ph]
                   for a, per, long, deg, ph in water["swell"]], float)
    e = water["eddies"]
    rng = np.random.default_rng(e["seed"])
    tide = water["tide"]
    tb = np.zeros((e["count"], 9))
    for i in range(e["count"]):
        q = rng.normal(size=3)
        q *= 2 * np.pi / rng.uniform(0.4, 1.8) / np.linalg.norm(q)
        d = np.cross(q, rng.normal(size=3))
        d /= np.linalg.norm(d)
        tb[i] = [*q, *d, e["speed"], q[0] * tide[0] + q[2] * tide[1] + rng.uniform(-0.25, 0.25), rng.uniform(0, 6.28)]
    return wv, tb, np.array(tide, float)


@njit(cache=True)
def _water(P, t, wv, tb, cur, deep, top, vel, acc, disp, slow):
    """The water at each point of P (n, 3): its velocity, its acceleration, how far the swell has carried it from its place of rest, and the part
    of its velocity that carries things away for good (tide and eddies)."""
    H = top - deep
    for b in range(P.shape[0]):
        px, py, pz = P[b, 0], P[b, 1], P[b, 2]
        hy = min(max(py - deep, 0.0), H)
        ux = uy = uz = ax = ay = az = dx = dy = dz = 0.0
        for i in range(wv.shape[0]):
            a, om, kx, kz, ph = wv[i, 0], wv[i, 1], wv[i, 2], wv[i, 3], wv[i, 4]
            k = math.sqrt(kx * kx + kz * kz)
            th = kx * px + kz * pz - om * t + ph
            c, s = math.cos(th), math.sin(th)
            ch, sh = math.cosh(k * hy) / math.cosh(k * H), math.sinh(k * hy) / math.cosh(k * H)
            ux += a * om * ch * c * kx / k
            uz += a * om * ch * c * kz / k
            uy += a * om * sh * s
            ax += a * om * om * ch * s * kx / k
            az += a * om * om * ch * s * kz / k
            ay -= a * om * om * sh * c
            dx -= a * ch * s * kx / k
            dz -= a * ch * s * kz / k
            dy += a * sh * c
        f = 0.35 + 0.65 * hy / H
        wx, wy, wz = ux, uy, uz
        ux += cur[0] * f
        uz += cur[1] * f
        for i in range(tb.shape[0]):
            th = tb[i, 0] * px + tb[i, 1] * py + tb[i, 2] * pz - tb[i, 7] * t + tb[i, 8]
            s, c = math.sin(th) * tb[i, 6], -math.cos(th) * tb[i, 6] * tb[i, 7]
            ux += tb[i, 3] * s
            uy += tb[i, 4] * s
            uz += tb[i, 5] * s
            ax += tb[i, 3] * c
            ay += tb[i, 4] * c
            az += tb[i, 5] * c
        vel[b, 0], vel[b, 1], vel[b, 2] = ux, uy, uz
        acc[b, 0], acc[b, 1], acc[b, 2] = ax, ay, az
        disp[b, 0], disp[b, 1], disp[b, 2] = dx, dy, dz
        slow[b, 0], slow[b, 1], slow[b, 2] = ux - wx, uy - wy, uz - wz


# --------------------------------------------------------------------------------------------------------------- what a fish does

@njit(cache=True)
def _wrap(a):
    return (a + math.pi) % (2 * math.pi) - math.pi


@njit(cache=True)
def _clip(v, lo, hi):
    return lo if v < lo else hi if v > hi else v


@njit(cache=True)
def _steer(dt, first, want, urgent, face, still, stay, coast, flow, par, fwd, vel, u, rates, yawing, turn, speed, climb, ask, cmd, idle, level, rphase, hz, hz0, amp, more):
    """What each fish of one kind asks of its body for the velocity it wants through the water (`want`, m/s, world). Slow, it rows: each
    side fin's effort forward and upward (`cmd`: left forward, left up, right forward, right up; -1..1). Faster than its rowing pace
    (`par` 0), or frightened, it beats its tail: a turning rate, a speed and a slope for its Motor. par (fish, 8): its rowing pace m/s, its
    hardest turn rad/s, its steepest slope, strokes a second at full effort, the least speed it swims, its fastest, 1 if it rows, its cruise
    m/s. hz, hz0, amp, more: its Motor's beat rate, the rate at its cruise, the beat's strength and what the Motor has learnt of its turning: a
    fish that rows holds its tail still (the Motor would beat it whenever the swell carries the fish backward), and a frightened one starts
    its tail at once. A fish on its tail holds its side fins to its body, and what it feels of its turning is evened out over the beat (`yawing`):
    fins that answered each beat's own swing of the head would flare twice a beat, and brake it to half its speed. `coast`: it lets itself glide,
    and does not row against its own way to slow down. `stay`: it keeps its place, and its heading `face`. ask, cmd: the efforts it means to make, and makes (two lags); idle: how much it fans.
    level: how much it holds itself level (LEVEL)"""
    late = min(dt / ROW_LAG, 1.0)
    for f in range(fwd.shape[0]):
        b = first + f
        pace, most, steep, strokes, least, fastest, rows = par[f, 0], par[f, 1], par[f, 2], par[f, 3], par[f, 4], par[f, 5], par[f, 6] > 0
        wx, wy, wz = want[b, 0], want[b, 1], want[b, 2]
        ws = math.sqrt(wx * wx + wz * wz)
        w3 = math.sqrt(ws * ws + wy * wy)
        fx, fz = fwd[f, 0], fwd[f, 2]
        along = flow[b, 0] * fwd[f, 0] + flow[b, 1] * fwd[f, 1] + flow[b, 2] * fwd[f, 2]        # the water's own speed along its nose
        through = u[f] - along                                                                 # its speed through the water
        gx, gz = vel[f, 0] - flow[b, 0], vel[f, 2] - flow[b, 2]
        if math.sqrt(gx * gx + gz * gz) > .6 * pace:           # it steers by where it is going, when it is going: a bend swings the nose at once
            fx, fz = gx, gz
        yaw = math.atan2(fx, -fz)
        # one that keeps its place keeps its heading too, and rows ahead or astern as the water asks
        err = _wrap((face[b] if stay[b] or ws < .02 * pace + .003 else math.atan2(wx, -wz)) - yaw)
        if not rows:                                           # one that only has its tail rises and sinks by going on ahead: a way straight up is no heading
            err *= _clip(2.5 * ws / max(w3, 1e-6) - .25, 0.0, 1.0)
        urg = _clip(urgent[b], 0.0, 1.0)
        hard = most * (.5 + 1.5 * urg)
        spin = _clip(K_HEAD * err, -hard, hard)
        ahead = math.cos(err)
        if rows:
            swims = min(w3, ws / math.cos(steep))                # what of it a tail can do: a way steeper than it can point itself is rowed
            tail = 0.0 if stay[b] else max(_clip((swims - .8 * pace) / (.4 * pace), 0.0, 1.0), urg if swims > .3 * pace else 0.0)
        else:
            tail = 1.0
        speed[f] = tail * max(min(max((w3 if not rows else ws) * max(ahead, .2), least), fastest) + along, 0.0)
        climb[f] = tail * _clip(math.atan2(wy, max(ws, .5 * pace)), -steep, steep)
        if urg > .5 and tail > .5 and w3 > pace:                # a fright: a fast start
            hz[f] = max(hz[f], (1 + START * urg) * hz0[f])
            amp[f] = max(amp[f], urg)
        if not rows:
            turn[f] = spin
        else:
            # a rowing fish's spine: as the Motor bends it for a path's curve at its rowing pace or faster; slower, a gentle bend into the turn
            # (the Motor alone would bend it double at a creep: it takes the curve of a path the fish is not on)
            slow = max(u[f], .15 * par[f, 7]) / max(u[f], pace)
            turn[f] = spin * slow * _clip(.35 + through / (.5 * pace), 0.0, 1.0)
            if tail < 1.0:
                amp[f] = min(amp[f], tail)
                more[f] = 0.0
            long = wx * fwd[f, 0] + wz * fwd[f, 2] if stay[b] else ws * max(ahead, -.3)
            go = (1 - tail) * _clip(K_GO * long / pace + K_U * (long - through) / pace, -1.0, 1.0)
            if coast[b]:
                go = max(go, 0.0)
            turning = (1 - tail) * -rates[f, 1] + tail * yawing[f]
            twist = _clip(K_R * (spin - turning) / most, -1.0, 1.0) * (1 - .5 * _clip(through / (1.5 * pace), 0.0, 1.0)) * (1 - .85 * tail)
            up = (1 - .9 * tail) * _clip(K_Y * (wy - (vel[f, 1] - flow[b, 1])) / (.5 * pace), -1.0, 1.0)
            fan = IDLE * (1 - tail) * (0.0 if coast[b] and through > .4 * pace else 1.0)
            if still[b]:                                        # at rest on the rock: its fins are folded
                go, twist, up, fan = 0.0, 0.0, 0.0, 0.0
            ask[b, 0] += (_clip(go + twist, -1.0, 1.0) - ask[b, 0]) * late
            ask[b, 1] += (up - ask[b, 1]) * late
            ask[b, 2] += (_clip(go - twist, -1.0, 1.0) - ask[b, 2]) * late
            ask[b, 3] += (up - ask[b, 3]) * late
            for q in range(4):
                cmd[b, q] += (ask[b, q] - cmd[b, q]) * late
            idle[b] += (fan - idle[b]) * dt / .4
            level[b] += ((0.0 if coast[b] and through > .4 * pace else 1 - tail) - level[b]) * dt / .4
            effort = min(max(math.sqrt(cmd[b, 0] ** 2 + cmd[b, 1] ** 2), math.sqrt(cmd[b, 2] ** 2 + cmd[b, 3] ** 2)), 1.0)
            rphase[b] += strokes * (.35 + .65 * effort) * dt


@njit(cache=True)
def _row(first, piece0, arm, sweep, cmd, idle, rphase, pr, pt, pn, pb):
    """The rowing fins' pieces now. Each is a plate on an arm (`arm` metres from the fin's root, where swim.Spine has just put the piece),
    swung about the root by `sweep` radians times its effort. The power stroke goes against the push it wants (aft for a push forward, down
    for a push up) with the plate broadside; it comes back edge on. With little to push for it fans to and fro broadside both ways (`idle`).
    In the body's axes: x right, y up, z to the tail."""
    two_pi = 2 * math.pi
    for f in range(arm.shape[0]):
        b = first + f
        ph = two_pi * rphase[b]
        s, c = math.sin(ph), math.cos(ph)
        w = .5 + .5 * math.tanh(4 * s)                         # 1 through the power stroke, 0 on the way back
        for side in range(2):
            e = piece0 + f * PER + NS + 2 + side
            sign = -1.0 if side == 0 else 1.0
            cf, cu = cmd[b, 2 * side], cmd[b, 2 * side + 1]
            d = math.sqrt(cf * cf + cu * cu)
            sy, sz = (-cu / d, cf / d) if d > 1e-6 else (0.0, 1.0)      # the way the power stroke sweeps: against the push it wants
            most = min(math.sqrt(d * d + idle[b] * idle[b]), 1.0)
            out = min(most / FOLD_AT, 1.0)                              # a fin that does nothing lies back along the body, flat against it
            psi = (1 - w) * out * math.pi / 2 * (d / most if most > 1e-6 else 0.0)      # the plate's turn about its arm: 0 broadside, a quarter turn edge on
            g = -sweep[f] * most * c
            sg, cg = math.sin(g), math.cos(g)
            rx, ry, rz = sign * cg, sg * sy, sg * sz                    # along the arm
            gx, gy, gz = -sign * sg, cg * sy, cg * sz                   # the way the plate travels
            th = -sign * FOLD * (1 - out)                               # folded: both turned about the body's up axis, the arm toward the tail
            ct, st = math.cos(th), math.sin(th)
            rx, rz = rx * ct + rz * st, -rx * st + rz * ct
            gx, gz = gx * ct + gz * st, -gx * st + gz * ct
            cx, cy, cz = ry * gz - rz * gy, rz * gx - rx * gz, rx * gy - ry * gx
            cp, sp = math.cos(psi), math.sin(psi)
            pr[e, 0], pr[e, 1], pr[e, 2] = pr[e, 0] + arm[f] * rx, pr[e, 1] + arm[f] * ry, pr[e, 2] + arm[f] * rz
            pt[e, 0], pt[e, 1], pt[e, 2] = rx, ry, rz
            pn[e, 0], pn[e, 1], pn[e, 2] = cp * gx + sp * cx, cp * gy + sp * cy, cp * gz + sp * cz
            pb[e, 0], pb[e, 1], pb[e, 2] = -sp * gx + cp * cx, -sp * gy + cp * cy, -sp * gz + cp * cz


# --------------------------------------------------------------------------------------------------------------- what it meets

@njit(cache=True)
def _floor(x, z, ledge, bed):
    """The rock's height under a place: the ledge's top right of its edge, the forest's bed left of it."""
    return ledge[0] - ledge[1] * z if x > ledge[2] + ledge[3] * z else bed


@njit(cache=True)
def _share(f, table):
    """The plants' travel by height (the scene's `column.sway`): the share of the water's travel at this share of the plant's height."""
    for i in range(1, table.shape[0]):
        if f <= table[i, 0]:
            a = (f - table[i - 1, 0]) / max(table[i, 0] - table[i - 1, 0], 1e-9)
            return table[i - 1, 1] + a * (table[i, 1] - table[i - 1, 1])
    return table[table.shape[0] - 1, 1]


@njit(cache=True)
def _axis(c, y, cols, sway, table):
    """Where plant c's stem bundle is at height y just now: (x, z). cols: x, z, foot, top, radius of its blades, lean; sway (plants, 2): how
    far the water has carried its top."""
    f = _clip((y - cols[c, 2]) / max(cols[c, 3] - cols[c, 2], 1e-6), 0.0, 1.0)
    s = _share(f, table)
    return cols[c, 0] + cols[c, 5] * min(1.0, 1.6 * f) ** 1.5 + s * sway[c, 0], cols[c, 1] + s * sway[c, 1]


@njit(cache=True)
def _push(X, R, xi, pr, mu, half, mass, length, acc, bump, ledge, bed, top, balls, cols, sway, table, stem, sits, still, push, touched, met):
    """The newtons on every piece that swim.py does not make: the swell's pressure (the piece's mass times the water's acceleration), another
    animal's skin (`bump`, an acceleration, from the last look round), and the springs of what a body must not enter: glass, surface, rock,
    boulders, the plants' stems. half: each piece's half thickness. touched: how often a body began to press on each (glass, surface, rock,
    boulder, stem), for the count that says steering did its work. `sits` bodies rest on rock and are not counted there; one that is `still` has hold of the rock with its
    fins when it is within REACH of it, or the swell would lift it off. met: how many of its pieces pressed on something a tick ago."""
    norm = math.sqrt(1 + ledge[3] * ledge[3])
    at, v = np.empty(3), np.empty(3)
    hit = np.zeros(5, np.bool_)
    for b in range(X.shape[0]):
        m = mass[b]
        k, c = STIFF * STIFF / max(met[b], 2), 2 * STIFF / max(met[b], 2)      # shared by the pieces that pressed a tick ago: a head alone is stopped as hard as a flank
        met[b] = 0
        reach = .75 * length[b] + .15
        hit[:] = False
        near_ball = np.zeros(balls.shape[0], np.bool_)
        any_ball = False
        for j in range(balls.shape[0]):
            dx, dy, dz = X[b, 0] - balls[j, 0], X[b, 1] - balls[j, 1], X[b, 2] - balls[j, 2]
            r = balls[j, 3] + reach
            if dx * dx + dy * dy + dz * dz < r * r:
                near_ball[j], any_ball = True, True
        near_col = np.zeros(cols.shape[0], np.bool_)
        any_col = False
        for j in range(cols.shape[0]):
            if X[b, 1] - reach > cols[j, 3] or X[b, 1] + reach < cols[j, 2]:
                continue
            ax, az = _axis(j, X[b, 1], cols, sway, table)
            dx, dz = X[b, 0] - ax, X[b, 2] - az
            r = stem + reach + .3                               # the stem leans a little between a body's ends
            if dx * dx + dz * dz < r * r:
                near_col[j], any_col = True, True
        face = (X[b, 0] - ledge[2] - ledge[3] * X[b, 2]) / norm
        if (not any_ball and not any_col and X[b, 2] + reach < GLASS and X[b, 1] + reach < top and X[b, 1] - reach > bed
                and (face < -reach or X[b, 1] - reach > ledge[0] - ledge[1] * (X[b, 2] - reach))):
            for e in range(b * PER, (b + 1) * PER):             # in open water: nothing to meet
                for i in range(3):
                    push[e, i] = mu[e] * (acc[b, i] + bump[b, i])
            for q in range(5):
                touched[b, q] = 0
            continue
        for e in range(b * PER, b * PER + NS):
            for i in range(3):
                at[i] = X[b, i] + R[b, i, 0] * pr[e, 0] + R[b, i, 1] * pr[e, 1] + R[b, i, 2] * pr[e, 2]
                push[e, i] = mu[e] * (acc[b, i] + bump[b, i])
            v[0] = xi[b, 0] + xi[b, 4] * (at[2] - X[b, 2]) - xi[b, 5] * (at[1] - X[b, 1])
            v[1] = xi[b, 1] + xi[b, 5] * (at[0] - X[b, 0]) - xi[b, 3] * (at[2] - X[b, 2])
            v[2] = xi[b, 2] + xi[b, 3] * (at[1] - X[b, 1]) - xi[b, 4] * (at[0] - X[b, 0])
            h, was = half[e], push[e, 0] + push[e, 1] + push[e, 2]
            past = at[2] + h - GLASS                            # the glass
            if past > 0:
                push[e, 2] -= max(m * (k * past + c * v[2]), 0.0)
                hit[0] = True
            past = at[1] + h - top                              # the surface
            if past > 0:
                push[e, 1] -= max(m * (k * past + c * v[1]), 0.0)
                hit[1] = True
            # the rock: the bed everywhere; the ledge is a solid with a top and a face, and a piece inside it leaves by the nearer of the two
            rub = False
            hold = REACH if still[b] else 0.0
            past = bed + h - at[1]
            if past > 0:
                push[e, 1] += max(m * (k * past - c * v[1]), 0.0)
                rub = True
            elif past > -hold:
                rub = True
            under = ledge[0] - ledge[1] * at[2] + h - at[1]
            inside = (at[0] - ledge[2] - ledge[3] * at[2]) / norm + h
            if under > 0 and inside > 0:
                if under <= inside:
                    push[e, 1] += max(m * (k * under - c * v[1]), 0.0)
                else:
                    out = (-v[0] + ledge[3] * v[2]) / norm          # its speed out of the face
                    f = max(m * (k * inside - c * out), 0.0)
                    push[e, 0] -= f / norm
                    push[e, 2] += f * ledge[3] / norm
                rub = True
            if any_ball:
                for j in range(balls.shape[0]):
                    if not near_ball[j]:
                        continue
                    dx, dy, dz = at[0] - balls[j, 0], at[1] - balls[j, 1], at[2] - balls[j, 2]
                    d = math.sqrt(dx * dx + dy * dy + dz * dz)
                    past = balls[j, 3] + h - d
                    if past > -hold:
                        rub = True
                    if past > 0 and d > 1e-6:
                        f = max(m * (k * past - c * (v[0] * dx + v[1] * dy + v[2] * dz) / d), 0.0)
                        push[e, 0] += f * dx / d
                        push[e, 1] += f * dy / d
                        push[e, 2] += f * dz / d
                        if balls[j, 4] > 0:
                            hit[3] = True
                        rub = True
            if any_col:
                for j in range(cols.shape[0]):
                    if not near_col[j] or at[1] > cols[j, 3] or at[1] < cols[j, 2]:
                        continue
                    ax, az = _axis(j, at[1], cols, sway, table)
                    dx, dz = at[0] - ax, at[2] - az
                    d = math.sqrt(dx * dx + dz * dz)
                    past = stem + h - d
                    if past > 0 and d > 1e-6:
                        f = max(m * (k * past - c * (v[0] * dx + v[2] * dz) / d), 0.0)
                        push[e, 0] += f * dx / d
                        push[e, 2] += f * dz / d
                        hit[4] = True
            if push[e, 0] + push[e, 1] + push[e, 2] != was:
                met[b] += 1
            if rub:                                             # rock rubs; one that sits on it grips with its fins as well
                hit[2] = hit[2] or not still[b]
                grip = RUB * (10.0 if still[b] else 1.0)
                for i in range(3):
                    push[e, i] -= grip * mu[e] * v[i]
        for e in range(b * PER + NS, (b + 1) * PER):            # its fins: carried by the swell like the rest of it
            for i in range(3):
                push[e, i] = mu[e] * (acc[b, i] + bump[b, i])
        for q in range(5):
            if hit[q] and not touched[b, q] and not (sits[b] and (q == 2 or q == 3)):
                touched[b, 5 + q] += 1
            touched[b, q] = 1 if hit[q] else 0


class Bodies:
    """Every animal of the forest as one set of bodies. `rows`: the scene's species rows in order; `lengths`: each animal's length (in
    the order of the rows); `X`, `yaw`: where each begins and how it faces. Each tick the world gives `want` (the velocity each wants
    through the water, m/s), `urgent` (0 calm .. 1 frightened) and `face` (the heading it keeps when it wants to go nowhere), and calls
    step(dt, t)."""

    def __init__(self, rows: list[dict], lengths: np.ndarray, X: np.ndarray, yaw: np.ndarray, water: dict, geometry: dict, seed: int = 0):
        n = len(lengths)
        self.n, self.L = n, np.asarray(lengths, float)
        self.p = W.Pieces(np.repeat(np.arange(n), PER))
        self.owner = self.p.owner
        rng = np.random.default_rng([seed, 5])
        self.groups, self.kind = [], np.zeros(n, np.int64)
        sink, righting, self.mass = np.zeros(n), np.zeros(n), np.zeros(n)
        self.half = np.zeros(n * PER)                           # each piece's half thickness, for what it meets
        self.girth, self.rows = np.zeros(n), np.zeros(n, bool)  # each body's half thickness at its thickest; does it row
        self.sits = np.zeros(n, bool)
        first = 0
        for k, row in enumerate(rows):
            m = int(row["count"])
            at, who = slice(first * PER, (first + m) * PER), np.arange(first, first + m)
            body, sw, rw, L = row["body"], row["swim"], row.get("row"), self.L[who]
            depth, width, tall = outline(body)
            sp = Coarse(self.p, at, m, L, tuple(float(a) for a in body["swing"]), float(body["pivot"]), float(body["wave"]), STATIONS, depth, width, tall,
                        density=float(body.get("density", 1.0)), drag=float(body["drag"]), fins=fins(body, rw), tail_from=END)
            sp.phase[:] = rng.uniform(0, 1, m)
            sp.shape()
            cruise = sw["cruise_bl"] * L
            mo = W.Motor(sp, 1.0, 1.0, bend_rate=float(sw["nimble"]), lean_most=.4 if sw["heavy"] > .01 else .15, arch_most=.12)
            mo.hz0, mo.u0 = sw["cruise_bl"] / sw["stride"] * np.ones(m), cruise.copy()           # beats a second at its cruise: its pace over its stride
            mo.hz, mo.speed = mo.hz0.copy(), np.zeros(m)
            if not sw["heavy"] > .01:                                                             # it weighs nothing: its nose points along its path
                mo.k_path, mo.trim = .25, (-.05, .05)
            if rw:                                                                                # a small light fish answers its own pitching gently, or it flutters
                mo.k_pitch, mo.k_rate, mo.lean_most, mo.arch_most = 2.0, .3, .15, .25
            else:                                                                                 # the swim module's own (5, 2) shiver on a body this light
                mo.k_pitch, mo.k_rate = 4.0, .6
            par = np.zeros((m, 8))
            par[:, 0] = (sw["gait_bl"] * L) if rw else cruise
            par[:, 1], par[:, 2] = sw["turn"], sw["steep"]
            par[:, 3] = rw["hz"] if rw else 0.0
            par[:, 4], par[:, 5], par[:, 6], par[:, 7] = sw["least"] * cruise, sw["burst_bl"] * L, 1.0 if rw else 0.0, cruise
            arm = (.6 * rw["long"] * L) if rw else np.zeros(m)
            if rw:                                              # the rowing plates: drag broadside, next to none edge on; they carry no lift of their own
                idx = (who[:, None] * PER + NS + 2 + np.arange(2)[None]).ravel()
                area = np.repeat(rw["area"] * L ** 2, 2)
                self.p.kn[idx], self.p.kb[idx], self.p.kt[idx] = .5 * W.RHO * rw["drag"] * area, .5 * W.RHO * .04 * area, .5 * W.RHO * .02 * area
                self.p.ln[idx] = self.p.lb[idx] = 0.0
            self.groups.append({"row": row, "who": who, "spine": sp, "motor": mo, "par": par, "arm": arm, "sweep": np.full(m, float(rw["sweep"]) if rw else 0.0),
                                "rows": bool(rw), "first": first, "sensed": False})
            self.kind[who], self.rows[who], self.sits[who] = k, bool(rw), row["habit"]["place"] == "perch"
            self.mass[who] = sp.mass
            sink[who] = sp.mass * W.G * sw["heavy"]
            righting[who] = sp.mass * W.G * body["upright"] * L
            thick = np.concatenate([np.maximum(width, .5 * tall) / 2, np.zeros(4)])
            thick[[0, NS - 1]] += TIP                                                             # the snout and the tail's edge lie beyond the outermost pieces
            self.half[at] = (thick[None] * L[:, None] + (0.0 if self.sits[who[0]] else CUSHION)).ravel()
            self.girth[who] = .5 * max(float(body["wide"]), .6 * float(body["deep"])) * L
            first += m
        c, s = np.cos(yaw), np.sin(yaw)
        z, o = np.zeros(n), np.ones(n)
        R = np.stack([np.stack([c, z, -s], 1), np.stack([z, o, z], 1), np.stack([s, z, c], 1)], 1)       # columns: right, up, tail
        self.swim = W.Swim(self.p, X, R, sink=sink, righting=righting)
        self.swim.start(np.zeros((n, 3)))
        self.X, self.R, self.xi = self.swim.X, self.swim.R, self.swim.xi
        self.want, self.urgent, self.face = np.zeros((n, 3)), np.zeros(n), np.asarray(yaw, float).copy()
        self.still = np.zeros(n, bool)                          # at rest on the rock: it does not row
        self.coast = np.zeros(n, bool)                          # it lets itself glide
        self.stay = np.zeros(n, bool)                           # it is where it likes to be: it keeps its place and its heading
        self.ask, self.cmd, self.idle, self.rphase = np.zeros((n, 4)), np.zeros((n, 4)), np.zeros(n), rng.uniform(0, 1, n)
        self.level = self.rows.astype(float)
        self.loose, self.held = righting, np.where(self.rows, np.maximum(np.where(self.sits, 3.0, 1.0) * LEVEL * self.mass * W.G * self.L, righting), righting)      # one that sits props itself on its lower fins
        self.bump = np.zeros((n, 3))                            # another skin's press, as an acceleration (the world's look round writes it)
        self.vel, self.acc, self.disp, self.slow = np.zeros((n, 3)), np.zeros((n, 3)), np.zeros((n, 3)), np.zeros((n, 3))
        self.push, self.touched, self.met = np.zeros((n * PER, 3)), np.zeros((n, 10), np.int64), np.zeros(n, np.int64)
        self.wv, self.tb, self.cur = sea(water)
        self.bed, self.top = float(water["bed"]), float(water["surface"])
        g = geometry
        self.ledge, self.balls, self.cols, self.table, self.stem = g["ledge"], g["balls"], g["cols"], g["table"], float(g["stem"])
        self.late = float(g["late_s"])
        self.sway, self._tops, self._z3 = np.zeros((len(self.cols), 2)), np.ascontiguousarray(self.cols[:, [0, 3, 1]]), np.zeros((len(self.cols), 3))
        self._tops[:, 1] = self.top
        self._d3 = np.zeros((len(self.cols), 3))
        self.fwd = np.zeros((n, 3))                             # each one's nose, the beat's swing evened out
        self.fwd[:] = -R[:, :, 2]
        self.pitch, self.u = np.zeros(n), np.zeros(n)

    def waters(self, t: float) -> None:
        """The water at every body now, and how far it has carried each plant's top (a little late: the plant follows the water)."""
        _water(self.X, t, self.wv, self.tb, self.cur, self.bed, self.top, self.vel, self.acc, self.disp, self.slow)
        _water(self._tops, t - self.late, self.wv, self.tb[:0], self.cur * 0, self.bed, self.top, self._z3, self._z3, self._d3, self._z3)
        self.sway[:, 0], self.sway[:, 1] = self._d3[:, 0], self._d3[:, 2]

    def step(self, dt: float, t: float) -> None:
        sw, p = self.swim, self.p
        self.waters(t)
        for g in self.groups:
            m, who, f0 = g["motor"], g["who"], g["first"]
            m.sense(sw, who, dt)
            _steer(dt, f0, self.want, self.urgent, self.face, self.still, self.stay, self.coast, self.vel, g["par"], m.fwd, m.vel, m.u, m.rates, m.yawing, m.turn, m.speed, m.climb,
                   self.ask, self.cmd, self.idle, self.level, self.rphase, m.hz, m.hz0, g["spine"].amp, m.more)
            m.act(dt)
            if g["rows"]:
                _row(f0, f0 * PER, g["arm"], g["sweep"], self.cmd, self.idle, self.rphase, p.r, p.t, p.n, p.b)
            self.fwd[who], self.pitch[who], self.u[who] = m.fwd, m.pitch, m.u
        _push(self.X, self.R, self.xi, p.r, p.mu, self.half, self.mass, self.L, self.acc, self.bump, self.ledge, self.bed, self.top, self.balls, self.cols,
              self.sway, self.table, self.stem, self.sits, self.still, self.push, self.touched, self.met)
        sw.righting = self.loose + (self.held - self.loose) * self.level
        flow = self.vel[self.owner]
        sw.step(dt, water=lambda at: flow, push=self.push)

    # -- for the wire, the films and the checks

    def state(self) -> dict:
        """What a material is told of each body beyond where it is: phase (the tail's beat, turns), amp (its strength, 0 a glide .. 1 the
        full drawn swing), bend (the spine's steady bend, radians snout to tail tip, + to the right), pect (the side fins' stroke, turns),
        pamp (their effort 0..1), k (left fin's push forward, right fin's push forward, both fins' push upward; each -1..1)."""
        phase, amp, bend = (np.concatenate([getattr(g["spine"], k) for g in self.groups]) for k in ("phase", "amp", "bend"))
        c = self.cmd
        pamp = np.minimum(np.hypot(np.maximum(np.hypot(c[:, 0], c[:, 1]), np.hypot(c[:, 2], c[:, 3])), self.idle), 1.0) * self.rows
        return {"phase": phase, "amp": amp, "bend": bend, "pect": self.rphase, "pamp": pamp, "k": np.stack([c[:, 0], c[:, 2], c[:, 1]], 1) * self.rows[:, None]}

    def lines(self) -> np.ndarray:
        """(bodies, 17, 3): every body's middle line now in the world, snout to tail tip (for a drawing and for the checks)."""
        out = np.zeros((self.n, len(Coarse.GRID), 3))
        for g in self.groups:
            x, y, z, _, _ = g["spine"].line()
            who = g["who"]
            local = np.stack([x, y, z], 2) * self.L[who, None, None]
            out[who] = np.einsum("bij,bkj->bki", self.R[who], local) + self.X[who, None, :]
        return out

    def controls(self) -> np.ndarray:
        """What each body's reflexes and wishes move, one row a body, for the chatter check: the four rowing efforts, the first fins' two
        angles, the tail fin's lean, the spine's bend."""
        fin = np.concatenate([g["spine"].fin[:, 0, :] for g in self.groups])
        lean, bend = (np.concatenate([getattr(g["spine"], k) for g in self.groups]) for k in ("lean", "bend"))
        return np.concatenate([self.cmd, fin, lean[:, None], bend[:, None]], 1)
