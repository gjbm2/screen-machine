"""What a fancy goldfish has that no other rowing fish has: a double tail on a short stalk, for aquarium/service/world/fins.py (`own=`, fins.md, "A kind's own code").

The body, the side fins, the balance and the reflexes are fins.py's. Here two fans hang like a tent on a stalk. The stalk swings; the fans trail softly behind
it and open and shut a little. Even beats push the fish along. To turn on the spot the open fan swings wide to the side the fish turns to, stays bent there while
the body comes round (bent, it slips edge on through the turn; straight, it would brake it), and comes back limp, which stops the turn. The stroke was found on the
movement stage's model beside the film (aquarium/tools/goldfish_motion.py, `Fins`; wip/goldfish/motion.md) and is the same here; its numbers are the scene's (`tail` in a
kind's `body`). What swims is the water's answer to these plates: nothing here sets a place, a heading or a speed.

    b = fins.Bodies(rows, L, X, yaw, seed, own={"ryukin": Fan})       # one class for every kind that has such a tail
    now(b)  -> swing, trail (rad), open (0..1), wave (turns), sail (rad), each (n,), and cloth (n, 23), body lengths: what the drawing needs (goldfish_move.hlsl)

The fins are cloth. Each fan has five rays with two points on each, half way out and at the end; the top fin has three points along its edge. A point is so light and so
broad that it stays with the water while its foot is moved away under it, and its ray's stiffness brings it back in a tenth of a second (the foot of a ray) to a third
(the limp ends of the outermost rays); the streaming of a fish that goes pulls the cloth straight. So the lobes lag behind the body's turn, fold over at their edges,
and close up again when it stops, out of what the fish does and nothing else. This is what is seen; the plates that push the water stay as the movement stage left them.
"""
from __future__ import annotations

import math

import numpy as np

from aquarium.service.world import fins as FN
from aquarium.service.world import swim as W

fast = FN.fast_for(__file__, "fins.py")
lerp = FN.lerp

STALK, LONG, FAN, UP = .88, .56, math.radians(64), math.radians(-8)            # where the stalk begins to bend (of the length from snout to tail root), the fans' length, half the angle they open to, the tail's own line
SPLAY, FLARE = math.radians(28), math.radians(18)                             # the plates' lean: upper edges together, lower edges apart; and outward from the tail's line
ALONG = (1 / 6, 1 / 2, 5 / 6)
COS_S, SIN_S = math.cos(SPLAY), math.sin(SPLAY)
TOP = .66                                                                     # the top fin's middle over the body's

# a kind's `tail` numbers, and what each is left out. Angles in radians, times in seconds for a fish of the kind's own length
NUMBERS = {"idle_amp": .19, "idle_hz": 1.25, "push_amp": .785, "push_hz": 7.5,        # the waddle of one that goes nowhere; flat out
           "wide": 1.43, "out_s": .10, "stay_s": .22, "back_s": .40,                 # the turning swing: how far, how quickly out, how long it stays bent at most, how slowly back
           "begin": .50, "end": .16, "lead": .22, "full": .9,                         # off its heading by more than this it turns by its tail, until it will be within that; how far ahead it feels; how far off takes the whole swing
           "open": .84, "shut": .60, "breathe": .22,                                 # the fans at rest, on their limp way back, and how much they open and close by themselves
           "stiff": .03, "limp": .11, "rudder": .30,                                 # how far the fans trail the stalk (rad for each rad/s) held stiff and let go; how far the tail is held aside in a curve
           "size": 1.0}                                                               # the fans' area beside the ryukin's own
COLS = {k: i for i, k in enumerate(NUMBERS)}
for _k, _i in COLS.items():
    globals()["Q_" + _k] = _i
PHASE, AMP, HZ, BIAS, SWING, TRAIL, OPEN, LEAN, ON, WAY, SIDE, FROM, TO, T, LAST, MIX, AT, DOING, AHEAD, SAIL, OWN = range(21)


RAYS, HALF, TIP = 5, .16, .36                                                  # the cloth: rays a fan (the first is the upper edge); what 1 in the record is, half way out and at the end (body lengths)
TOPS = ((.52, .56, .05), (.73, .64, .15), (.97, .40, .28))                    # the top fin's points: from the snout, up from the middle line, seconds to come back
HANG_OUT, FLARE_OUT = .45, math.tan(math.radians(30))                          # as drawn: how far the lower rays hang out to the side, and how the lowest opens outward as it goes back (the upper edge not at all)
                                                                              # (a butterfly seen from behind, as the film's fans are; goldfish_move.hlsl's Hang.z, Hang.w)


@fast
def _cloth(dt, m, first, L, S, xi, R, was, w):
    """was (m, 10, 2, 3): where the feet's own places for the points were, body frame, lengths. w (m, 23): how far each point is from its place, along the sheet's own
    normal: left fan half way (5 rays), left tips (5), right half way, right tips; the top fin's three, to the fish's right."""
    cu, su = math.cos(UP), math.sin(UP)
    for f in range(m):
        i, Li, s = first + f, L[f], S[f]
        vx, vy, vz, ox, oy, oz = xi[i, 0] / Li, xi[i, 1] / Li, xi[i, 2] / Li, xi[i, 3], xi[i, 4], xi[i, 5]
        speed = math.sqrt(vx * vx + vy * vy + vz * vz)
        root, rest, op = s[SWING] + .6 * s[TRAIL], .4 * s[TRAIL], s[OPEN]
        for side in range(2):
            sd = -1.0 if side == 0 else 1.0
            for ray in range(RAYS):
                xr = 1 - ray / 2
                low = .5 * (1 - xr)
                hung, th = .06 + HANG_OUT * low ** 1.2, xr * op * FAN
                limp = 1 + .7 * xr * xr                                       # the outermost rays are the limpest
                for out in range(2):
                    r = LONG * (.5 if out == 0 else 1.0)
                    a, u = r * math.cos(th), r * math.sin(th)
                    wide = sd * (r * hung + a * FLARE_OUT * low) * (.35 + .65 * op)
                    g, k = root + rest * a / LONG, 5 * side + ray
                    x = (1 - STALK) * math.sin(.5 * root) + a * math.sin(root + .5 * rest * a / LONG) + math.cos(g) * wide
                    z = (1 - STALK) * math.cos(.5 * root) + a * math.cos(root + .5 * rest * a / LONG) - math.sin(g) * wide
                    px, py, pz = x, z * su + u * cu, STALK - .5 + z * cu - u * su
                    dx, dy, dz = (px - was[f, k, out, 0]) / dt, (py - was[f, k, out, 1]) / dt, (pz - was[f, k, out, 2]) / dt
                    was[f, k, out, 0], was[f, k, out, 1], was[f, k, out, 2] = px, py, pz
                    ux, uy, uz = vx + dx + oy * pz - oz * py, vy + dy + oz * px - ox * pz, vz + dz + ox * py - oy * px
                    nx, ny, nz = math.cos(g) * COS_S, sd * SIN_S, -math.sin(g) * COS_S
                    slip = ux * nx + uy * ny + uz * nz + .15 * (R[i, 1, 0] * nx + R[i, 1, 1] * ny + R[i, 1, 2] * nz)       # and it sinks, a centimetre or two a second
                    at = 10 * side + 5 * out + ray
                    most, back = (HALF, 1 / (.060 * limp)) if out == 0 else (TIP, 1 / (.15 * limp))
                    back = (back + 1.2 * speed) * (1 + 3 * (w[f, at] / most) ** 2)
                    to = 0.0 if out == 0 else 2.4 * w[f, at - 5]                                     # the end of a ray goes on as its lower half bends
                    if ray > 0:                                                                    # the web between the rays
                        to += .35 * (w[f, at - 1] - w[f, at])
                    if ray < RAYS - 1:
                        to += .35 * (w[f, at + 1] - w[f, at])
                    w[f, at] = min(max((w[f, at] + dt * (back * to - slip)) / (1 + dt * back), -most), most)
        for j in range(3):
            z, y, late = TOPS[j][0] - .5, TOPS[j][1], TOPS[j][2]
            slip, back = vx + oy * z - oz * y, (1 / late + 1.2 * speed) * (1 + 3 * (w[f, 20 + j] / .17) ** 2)
            to = 0.0 if j == 0 else .5 * w[f, 19 + j]
            w[f, 20 + j] = min(max((w[f, 20 + j] + dt * (back * to - slip)) / (1 + dt * back), -.17), .17)


@fast
def _tail(dt, m, L, quick, C, first, face, want, stay, fwd, vel, rates, go, tip, pace, S, ex, base, pr, pt, pn, pb, mn, kn, kt, ln, sn, qn, lean, upb, right):
    for f in range(m):
        i, Li, s, q_ = first + f, L[f], S[f], quick[f]
        push = go[i]
        # how far it is off its heading, and how far it still will be shortly as fast as it is turning
        ws = math.sqrt(want[i, 0] ** 2 + want[i, 2] ** 2)
        to = face[i] if (stay[i] or ws < .12 * pace * Li) else math.atan2(want[i, 0], -want[i, 2])
        off = (to - math.atan2(fwd[i, 0], -fwd[i, 2]) + math.pi) % (2 * math.pi) - math.pi
        turning = -rates[i, 1]
        ahead = off - C[Q_lead] / q_ * turning
        s[AHEAD] = ahead
        s[DOING] = 1.0 if (abs(ahead) > C[Q_end] if s[DOING] else abs(off) > C[Q_begin]) else 0.0
        hard = min(max((abs(ahead) - .10) / .30, 0.0), 1.0) * s[DOING]
        s[AMP] += (lerp(C[Q_idle_amp], C[Q_push_amp], push) - s[AMP]) * min(dt / .10, 1.0)
        s[HZ] += (q_ * lerp(C[Q_idle_hz], C[Q_push_hz], push) - s[HZ]) * min(dt / .10, 1.0)
        s[PHASE] += s[HZ] * dt
        s[BIAS] += (C[Q_rudder] * min(max(ahead / .5, -1.0), 1.0) * push - s[BIAS]) * min(dt / .15, 1.0)
        even = s[BIAS] - s[AMP] * math.cos(2 * math.pi * s[PHASE])
        wanted = hard * (1 - push) > .5
        reach = C[Q_wide] * min(abs(ahead) / C[Q_full], 1.0)
        if not s[ON] and wanted:
            s[ON], s[WAY], s[SIDE], s[FROM], s[T] = 1.0, 1.0, (1.0 if ahead > 0 else -1.0), s[SWING], 0.0
            s[TO] = s[SIDE] * reach
            s[LAST] = max(C[Q_out_s] / q_ * abs(s[TO] - s[FROM]) / C[Q_wide], .05)
        if s[ON]:
            s[T] += dt
            x = min(s[T] / s[LAST], 1.0)
            s[AT] = s[FROM] + (s[TO] - s[FROM]) * .5 * (1 - math.cos(math.pi * x))
            if s[WAY] == 0 and (abs(turning) < .8 or not s[DOING]):        # bent, and the turn is over or has died away: let go
                x = 1.0
            if x >= 1:
                if s[WAY] > 0:                                              # out: now stay bent
                    s[WAY], s[FROM], s[T], s[LAST] = 0.0, s[TO], 0.0, C[Q_stay_s] / q_
                elif s[WAY] == 0:                                           # now back
                    s[WAY], s[FROM], s[TO], s[T], s[LAST] = -1.0, s[AT], 0.0, 0.0, C[Q_back_s] / q_
                elif wanted:
                    s[WAY], s[SIDE], s[FROM], s[T], s[LAST] = 1.0, (1.0 if ahead > 0 else -1.0), s[TO], 0.0, C[Q_out_s] / q_
                    s[TO] = s[SIDE] * reach
                else:
                    s[ON] = 0.0
        s[MIX] = min(max(s[MIX] + (1.0 if s[ON] else -1.0) * dt / .10, 0.0), 1.0)
        was = s[SWING]
        s[SWING] = lerp(even, s[AT], s[MIX])
        rate = (s[SWING] - was) / max(dt, 1e-6)
        out, back = s[MIX] * (s[WAY] >= 0), s[MIX] * (s[WAY] < 0)
        soft = lerp(C[Q_stiff], C[Q_limp], max(push, back)) * (1 - .7 * out)
        s[TRAIL] += (min(max(-soft * rate, -1.0), 1.0) - s[TRAIL]) * min(dt / .05, 1.0)
        idle = C[Q_open] * (1 + C[Q_breathe] * math.sin(.55 * 2 * math.pi * s[OWN]))
        s[OWN] += dt
        s[OPEN] += (min(idle + (1 - idle) * max(push, out) - (idle - C[Q_shut]) * back, 1.0) - s[OPEN]) * min(dt / .05, 1.0)
        s[LEAN] += (.6 * tip[i] - s[LEAN]) * min(dt / .2, 1.0)
        # the top fin, limp: the water that its place on the back moves through leans it over (drawn only)
        side = vel[i, 0] * right[i, 0] + vel[i, 1] * right[i, 1] + vel[i, 2] * right[i, 2] - .65 * Li * rates[i, 2] - .12 * Li * rates[i, 1]
        s[SAIL] += (min(max(-1.03 / Li * side, -.6), .6) - s[SAIL]) * min(dt / .12, 1.0)
        # the line: the stalk bends to the swing and a part of the trail, the fan curves on by the rest
        root, rest, cu, su = s[SWING] + .6 * s[TRAIL], .4 * s[TRAIL], math.cos(UP), math.sin(UP)
        x, z, g = 0.0, 0.0, 0.0
        for _ in range(4):
            g += root / 4
            x, z = x + (1 - STALK) / 4 * Li * math.sin(g - root / 8), z + (1 - STALK) / 4 * Li * math.cos(g - root / 8)
        k = math.sin(s[OPEN] * FAN) / math.sin(FAN)
        for j in range(3):
            step = (ALONG[j] - (ALONG[j - 1] if j else 0.0)) * LONG * Li
            g = root + rest * ALONG[j]
            mid = root + rest * (ALONG[j] - .5 * step / (LONG * Li))
            x, z = x + step * math.sin(mid), z + step * math.cos(mid)
            sg_, cg = math.sin(g), math.cos(g)
            for sd_ in range(2):
                e, sd = ex[f, 2 * j + sd_], (-1.0 if sd_ == 0 else 1.0)
                w = sd * ALONG[j] * LONG * Li * math.tan(FLARE)
                px, pz = x + w * cg, z - w * sg_
                pr[e, 0], pr[e, 1], pr[e, 2] = px, pz * su, (STALK - .5) * Li + pz * cu
                tx, tz = sg_ + sd * math.tan(FLARE) * cg, cg - sd * math.tan(FLARE) * sg_
                h = 1 / math.sqrt(tx * tx + tz * tz)
                tx, tz = tx * h, tz * h
                bx, by, bz = -sd * math.sin(SPLAY) * cg, math.cos(SPLAY), sd * math.sin(SPLAY) * sg_
                d = bx * tx + bz * tz
                bx, bz = bx - d * tx, bz - d * tz
                h = 1 / math.sqrt(bx * bx + by * by + bz * bz)
                bx, by, bz = bx * h, by * h, bz * h
                t = (tx, tz * su, tz * cu)
                b = (bx, by * cu + bz * su, -by * su + bz * cu)
                for q in range(3):
                    pt[e, q], pb[e, q] = t[q], b[q]
                for q in range(3):
                    pn[e, q] = b[(q + 1) % 3] * t[(q + 2) % 3] - b[(q + 2) % 3] * t[(q + 1) % 3]
                c = base[f, j]
                mn[e], kn[e], kt[e], ln[e], sn[e], qn[e], lean[e] = c[0] * k * k, c[1] * k, c[2] * k, c[3] * k, c[4] * k * k, .6 * c[4] * k * k, s[LEAN]


class Fan:
    """The two fans (three plates along each) and the top fin, as fins.py's own-code interface wants them."""
    pairs = 4
    at = (STALK, STALK, STALK, .62)

    def begin(self, b, g):
        rho, L = W.RHO, g.L[:, None]
        n = {**NUMBERS, **{k: v for k, v in g.row["body"].get("tail", {}).items() if not k.startswith("_")}}
        assert set(n) == set(NUMBERS), f"{g.row.get('name')}: no such tail numbers {set(n) - set(NUMBERS)}"
        g.mem["C"] = np.array([float(n[k]) for k in NUMBERS])
        size = n["size"]
        high = 2 * np.array(ALONG)[None] * LONG * L * np.sin(FAN) * size ** .5
        ds = LONG * L / 3 * size ** .5
        c = np.zeros((g.m, 3, 5))
        c[:, :, 0] = .35 * rho * np.pi / 4 * high ** 2 * ds                     # a short broad fan carries less water than a long strip as tall, and the two share it
        c[:, :, 1] = .5 * rho * 1.2 * .7 * high * ds                            # each stands half in the other's lee
        c[:, :, 2] = .5 * rho * .10 * high * ds                                 # soft cloth that streams: it drags, and stops the fish
        c[:, :, 3] = .5 * rho * 2.0 * .7 * high * ds
        c[:, 2, 4] = .35 * rho * np.pi / 4 * high[:, 2] ** 2
        g.mem["sizes"] = c
        s = g.mem["tail"] = np.zeros((g.m, 21))
        s[:, PHASE], s[:, AMP], s[:, HZ], s[:, OPEN], s[:, WAY], s[:, OWN] = b.now.phase[g.who], n["idle_amp"], n["idle_hz"], n["open"], 1.0, 1.9 * np.arange(g.m)
        g.mem["cloth"], g.mem["feet"] = np.zeros((g.m, 23)), np.full((g.m, 10, 2, 3), np.nan)
        p, top = b.p, g.extra[:, 6:8]
        high, long = .27 * L, .50 * L
        p.mn[top], p.kn[top], p.ln[top] = .25 * rho * np.pi / 4 * high ** 2 * long, .25 * rho * 1.2 * high * long * .8, .25 * rho * 2.0 * high * long * .8
        p.r[top], p.t[top], p.n[top], p.b[top] = np.array([0, .50, .20]) * g.L[:, None, None], (0, 0, 1), (1, 0, 0), (0, 1, 0)
        g.mem["top"] = p.r[top].copy()

    def shape(self, b, g, dt):
        p, top, N, w = b.p, g.extra[:, 6:8], b.now, g.who
        p.r[top], p.t[top], p.n[top], p.b[top] = g.mem["top"], (0, 0, 1), (1, 0, 0), (0, 1, 0)       # (the spine has just put it at its station)
        _tail(dt, g.m, g.L, b.quick[w], g.mem["C"], g.first, b.face, b.want, b.stay, N.fwd, N.vel, N.rates, N.go_ask, N.tip_ask, float(b.K[b.kind[g.first], FN.COL["pace"]]), g.mem["tail"], g.extra, g.mem["sizes"],
              p.r, p.t, p.n, p.b, p.mn, p.kn, p.kt, p.ln, p.sn, p.qn, p.lean, b.R[:, :, 1], b.R[:, :, 0])
        c, feet = g.mem["cloth"], g.mem["feet"]
        dt = max(dt, 1e-4)                                                     # (a look with no time in it moves nothing)
        if np.isnan(feet[0, 0, 0, 0]):                                         # the first step only finds where the points belong
            feet[:] = 0
            _cloth(dt, g.m, g.first, g.L, g.mem["tail"], b.xi, b.R, feet, c)
            c[:] = 0
        _cloth(dt, g.m, g.first, g.L, g.mem["tail"], b.xi, b.R, feet, c)


def now(b) -> dict:
    """Every fish's tail and top fin at this moment, for the record and the films."""
    s = np.concatenate([g.mem["tail"] for g in b.groups])
    return {"swing": s[:, SWING].copy(), "trail": s[:, TRAIL].copy(), "open": s[:, OPEN].copy(), "wave": s[:, PHASE].copy(), "sail": s[:, SAIL].copy(),
            "cloth": np.concatenate([g.mem["cloth"] for g in b.groups])}
