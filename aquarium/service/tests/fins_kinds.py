"""Four kinds for fins.py, as data: a clownfish, a mbuna, a discus and a ryukin, their numbers taken from those scenes' own models (home_reef_motion.py,
cichlid_motion.py, planted_motion.py, goldfish_motion.py). The ryukin's double tail is the worked example of a kind's own code. A scene copies the numbers
into its own file and goes on from there; this one is the tests' and the grey films' (aquarium/tools: none)."""
from __future__ import annotations

import math

import numpy as np

from aquarium.service.world import fins as FN
from aquarium.service.world import swim as W

fast = FN.fast_for(__file__, "fins.py", "solids.py")


def outline(s, top, low, width, soft):
    return np.stack([np.asarray(v, float) for v in (s, top, low, width, soft)], 1).tolist()


def rows(clown=1, mbuna=1, discus=1, ryukin=1):
    """The four rows, with how many of each."""
    s = np.array([0, .04, .10, .20, .30, .40, .50, .60, .70, .78, .85, .92, 1.0])
    tall = np.array([.03, .13, .215, .295, .335, .345, .32, .265, .185, .125, .03, .02, .012])
    deep = np.array([.03, .13, .215, .31, .40, .43, .44, .42, .33, .15, .22, .27, .24])
    wide = np.array([.02, .065, .105, .135, .145, .140, .120, .095, .065, .040, .012, .006, .004])
    clownfish = {
        "name": "clownfish", "count": clown, "length": .075,
        "body": {"outline": outline(s, tall / 2 + .01, tall / 2 - .01, wide, deep - tall), "swing": [.030, -.105, .200], "wave": 1.05, "pivot": .35, "drag": .02, "cross": 1.1,
                 "upright": .008, "soft": {"area": .035, "speed": 2.0}, "wings": {"at": .40, "area": .008},
                 "side": {"at": .31, "up": -.035, "long": .21, "area": .026, "drag": 2.0, "swing": .62, "back": .2, "droop": .15, "apart": .5},
                 # the waddle: its tail and its head never rest, and its two side fins take turns
                 "does": {"pace": 1.3, "cruise": 2.0, "fastest": 4.5, "stride": .55, "turn": 4.5, "snap": 7.0, "settle": 4.2, "bend_most": 1.9, "nimble": 12.0,
                          "steep": .85, "follow": 1.0, "idle_amp": .28, "idle_hz": 2.6, "flick_amp": .8, "flick_hz": 6.5, "curl": 3.0, "amp_most": 1.4, "ease": .7, "row_hz": 4.2}}}
    s = np.array([0, .03, .08, .15, .22, .30, .40, .50, .60, .70, .78, .84, .92, 1.0])
    top = [.012, .050, .095, .135, .150, .155, .150, .135, .110, .075, .055, .085, .120, .135]
    low = [.012, .040, .065, .090, .105, .115, .115, .105, .085, .060, .050, .085, .120, .135]
    wide = [.020, .060, .100, .130, .140, .135, .120, .095, .070, .045, .028, .012, .008, .004]
    soft = np.interp(s, [.26, .30, .40, .50, .60, .68, .74, .78], [0, .035, .045, .050, .060, .085, .070, 0]) + np.interp(
        s, [.54, .58, .64, .70, .74, .77], [0, .050, .080, .075, .040, 0])
    cichlid = {
        "name": "mbuna", "count": mbuna, "length": .11,
        "body": {"outline": outline(s, top, low, wide, soft), "swing": [.015, -.07, .165], "wave": 1.0, "pivot": .38, "drag": .012, "upright": .004,
                 "soft": {"area": .03, "speed": 1.6}, "wings": {"at": .42, "area": .008},
                 "side": {"at": .29, "up": -.05, "long": .22, "area": .0154, "drag": 2.5, "swing": .63, "back": .2, "droop": .56, "apart": 0.0},
                 "does": {"pace": .7, "cruise": 1.1, "fastest": 6.5, "stride": .6, "turn": 4.0, "snap": 9.0, "settle": 4.5, "bend_most": 2.2, "nimble": 14.0,
                          "flick_amp": .8, "flick_hz": 7.0, "curl": 3.0, "ease": .45, "amp_most": 1.3, "row_hz": 4.5}}}
    s = np.array([0.00, .04, .10, .18, .28, .40, .52, .64, .74, .82, .86, .93, 1.0])
    top = np.array([.015, .08, .165, .26, .33, .36, .34, .28, .19, .10, .07, .05, .02])
    low = np.array([.015, .065, .14, .245, .33, .37, .35, .28, .19, .10, .07, .05, .02])
    all_ = np.array([.04, .155, .335, .58, .79, .92, .95, .89, .78, .60, .38, .25, .34])
    wide = 2 * np.array([.012, .042, .07, .085, .09, .085, .07, .05, .03, .018, .012, .006, .004])
    plate = {
        "name": "discus", "count": discus, "length": .15,
        "body": {"outline": outline(s, top, low, wide, np.maximum(all_ - top - low, 0)), "swing": [.0, .0, .07], "wave": 1.2, "pivot": .44, "drag": .03, "cross": 1.15,
                 "upright": .0025, "tail_from": .87, "soft": {"area": .06, "speed": .8}, "wings": {"at": .40, "area": .006},
                 "side": {"at": .30, "up": -.06, "long": .24, "area": .0275, "drag": 2.2, "swing": .7, "back": .2, "droop": .1, "apart": .5},
                 # a stiff plate that turns itself slowly on its oars
                 "does": {"pace": .55, "cruise": .8, "fastest": 3.0, "stride": .5, "turn": 1.2, "snap": 3.5, "settle": 1.6, "bend_most": .8, "nimble": 3.5, "arch_most": .03,
                          "idle_amp": .15, "idle_hz": .8, "flick_amp": .9, "flick_hz": 4.0, "curl": 3.0, "row_hz": 4.0, "follow": .15}}}
    s = np.array([0, .06, .13, .19, .27, .34, .39, .49, .60, .72, .85, .93, 1.0])
    top = np.array([.05, .115, .16, .185, .20, .225, .315, .385, .395, .366, .29, .20, .07])
    low = np.array([.05, .085, .125, .19, .31, .43, .485, .54, .545, .51, .40, .21, .03])
    wide = 2 * np.array([.045, .10, .14, .17, .20, .245, .27, .295, .30, .285, .21, .12, .045])
    egg = {
        "name": "ryukin", "count": ryukin, "length": .115,                       # snout to the tail's root: its fan is its own (Ryukin, below)
        "body": {"outline": outline(s, top, low, wide, np.zeros(13)), "swing": [0, 0, 0], "wave": 1.0, "pivot": .5, "drag": .10, "upright": .004, "tail_from": 1.1,
                 "soft": {"area": .10, "speed": 2.2}, "wings": {"at": .60, "area": .04},
                 "side": {"at": .37, "up": -.30, "long": .27, "area": .038, "drag": 1.6, "swing": .7, "back": .2, "droop": .52, "apart": .5, "power": .40},
                 "does": {"pace": .5, "cruise": 1.3, "fastest": 1.6, "stride": .5, "turn": 2.0, "snap": 3.0, "settle": 1.5, "bend_most": 0.0, "idle_amp": 0.0,
                          "own_tail": 1.0, "steep": .85, "row_hz": 4.3}}}
    return [clownfish, cichlid, plate, egg]


# ------------------------------------------------------------------------------------------------------- a kind's own code: the ryukin's double tail
# Two fans leaning apart like a roof, on a short stalk. The stalk swings, the fan trails behind it and opens and shuts. Even beats push; one quick wide
# swing with the fan open and stiff, and a slow way back with it shut and limp, turn the fish about its own middle (goldfish_motion.py).

FAN, SPLAY, FLARE, LONG, UP = math.radians(64), math.radians(28), math.radians(18), .56, math.radians(-8)
ALONG = (1 / 6, 1 / 2, 5 / 6)
PHASE, AMP, HZ, BIAS, SWING, TRAIL, OPEN, LEAN, ON, WAY, SIDE, FROM, TO, T, LAST, MIX, AT, DOING = range(18)


@fast
def _tail(dt, m, L, turn, go, tip, first, S, ex, base, pr, pt, pn, pb, mn, kn, kt, ln, sn, qn, lean):
    """The fan's pieces: three along each side of it, from what the reflex asks (turn, go, tip)."""
    for f in range(m):
        i, Li, s = first + f, L[f], S[f]
        push = go[i]
        # one that is far off its heading turns by its tail until it nearly faces it; small corrections are its side fins' and a rudder's
        want = turn[i]
        s[DOING] = 1.0 if abs(want) > (.35 if s[DOING] else .95) else 0.0
        hard = want * s[DOING]
        s[AMP] += (lerp(.19, .785, push) - s[AMP]) * min(dt / .10, 1.0)
        s[HZ] += (lerp(1.25, 7.5, push) - s[HZ]) * min(dt / .10, 1.0)
        s[PHASE] += s[HZ] * dt
        s[BIAS] += (.30 * want * push - s[BIAS]) * min(dt / .15, 1.0)
        even = s[BIAS] - s[AMP] * math.cos(2 * math.pi * s[PHASE])
        wanted = abs(hard) * (1 - push) > .2
        reach = 1.257 * min(abs(hard) * .75 + .1, 1.0)
        if not s[ON] and wanted:                                    # a flick begins: out to the side it turns to
            s[ON], s[WAY], s[SIDE], s[FROM], s[T] = 1.0, 1.0, (1.0 if hard > 0 else -1.0), s[SWING], 0.0
            s[TO] = s[SIDE] * reach
            s[LAST] = max(.09 * abs(s[TO] - s[FROM]) / 1.95, .05)
        if s[ON]:
            s[T] += dt
            x = min(s[T] / s[LAST], 1.0)
            s[AT] = s[FROM] + (s[TO] - s[FROM]) * .5 * (1 - math.cos(math.pi * x))
            if x >= 1:
                if s[WAY] > 0:                                      # out: now back, slowly, and past the middle if there is more turning to do
                    s[WAY], s[FROM], s[T], s[LAST] = -1.0, s[TO], 0.0, .30
                    s[TO] = -s[SIDE] * reach * .55 if wanted else 0.0
                elif wanted:
                    s[WAY], s[SIDE], s[FROM], s[T], s[LAST] = 1.0, (1.0 if hard > 0 else -1.0), s[TO], 0.0, .09
                    s[TO] = s[SIDE] * reach
                else:
                    s[ON] = 0.0
        s[MIX] = min(max(s[MIX] + (1.0 if s[ON] else -1.0) * dt / .10, 0.0), 1.0)
        was = s[SWING]
        s[SWING] = lerp(even, s[AT], s[MIX])
        rate = (s[SWING] - was) / max(dt, 1e-6)
        out, back = s[MIX] * (s[WAY] > 0), s[MIX] * (s[WAY] < 0)
        soft = lerp(.03, .11, max(push, back)) * (1 - .7 * out)     # held stiff to turn, let go to push
        s[TRAIL] += (min(max(-soft * rate, -1.0), 1.0) - s[TRAIL]) * min(dt / .05, 1.0)
        idle = .80 * (1 + .22 * math.sin(.55 * 2 * math.pi * s[PHASE] / 1.25))
        s[OPEN] += (idle + (1 - idle) * max(push, out) - (idle - .20) * back - s[OPEN]) * min(dt / .05, 1.0)
        s[LEAN] += (.6 * tip[i] - s[LEAN]) * min(dt / .2, 1.0)
        # the line: the stalk bends to the swing (and a part of the trail), the fan curves on by the rest
        root, rest, cu, su = s[SWING] + .6 * s[TRAIL], .4 * s[TRAIL], math.cos(UP), math.sin(UP)
        x, z, g = 0.0, 0.0, 0.0
        for _ in range(4):
            g += root / 4
            x, z = x + .03 * Li * math.sin(g - root / 8), z + .03 * Li * math.cos(g - root / 8)
        k = math.sin(s[OPEN] * FAN) / math.sin(FAN)                 # its size in the water follows how far it is open
        for j in range(3):
            step = (ALONG[j] - (ALONG[j - 1] if j else 0.0)) * LONG * Li
            g = root + rest * ALONG[j]
            mid = root + rest * (ALONG[j] - .5 * step / (LONG * Li))
            x, z = x + step * math.sin(mid), z + step * math.cos(mid)
            sg_, cg = math.sin(g), math.cos(g)
            for side in range(2):
                e, sd = ex[f, 2 * j + side], (-1.0 if side == 0 else 1.0)
                off = sd * ALONG[j] * LONG * Li * math.tan(FLARE)
                # (the tail's own axes: its side, its line, its up)
                px, pz = x + off * cg, z - off * sg_
                pr[e, 0], pr[e, 1], pr[e, 2] = px, .02 * Li + pz * su, .38 * Li + pz * cu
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


lerp = FN.lerp


class Ryukin:
    pairs = 4                                     # three pieces along each fan, and the top fin in two halves
    at = (.88, .88, .88, .62)

    def begin(self, b, g):
        L, rho = g.L[:, None], W.RHO
        high = 2 * np.array(ALONG)[None] * LONG * L * np.sin(FAN)
        ds = LONG * L / 3
        c = np.zeros((g.m, 3, 5))
        c[:, :, 0] = .35 * rho * np.pi / 4 * high ** 2 * ds             # a short broad fan carries less water than a long strip as tall, and two share it
        c[:, :, 1] = .5 * rho * 1.2 * .7 * high * ds                    # each stands half in the other's lee
        c[:, :, 2] = .5 * rho * .10 * high * ds                         # soft cloth that streams: it drags, and stops the fish
        c[:, :, 3] = .5 * rho * 2.0 * .7 * high * ds
        c[:, 2, 4] = .35 * rho * np.pi / 4 * high[:, 2] ** 2
        g.mem["sizes"] = c
        s = g.mem["tail"] = np.zeros((g.m, 18))
        s[:, PHASE], s[:, AMP], s[:, HZ], s[:, OPEN] = b.now.phase[g.who], .19, 1.25, .8
        p, top = b.p, g.extra[:, 6:8]
        high, long = .27 * g.L[:, None], .50 * g.L[:, None]
        p.mn[top], p.kn[top], p.ln[top] = .25 * rho * np.pi / 4 * high ** 2 * long, .25 * rho * 1.2 * high * long * .8, .25 * rho * 2.0 * high * long * .8
        p.r[top], p.t[top], p.n[top], p.b[top] = np.array([0, .53, .15]) * g.L[:, None, None], (0, 0, 1), (1, 0, 0), (0, 1, 0)
        g.mem["top"] = p.r[top].copy()

    def shape(self, b, g, dt):
        p, top = b.p, g.extra[:, 6:8]
        p.r[top], p.t[top], p.n[top], p.b[top] = g.mem["top"], (0, 0, 1), (1, 0, 0), (0, 1, 0)       # (the spine has just put it at its station)
        _tail(dt, g.m, g.L, b.turn_ask, b.go_ask, b.tip_ask, g.first, g.mem["tail"], g.extra, g.mem["sizes"], p.r, p.t, p.n, p.b, p.mn, p.kn, p.kt, p.ln,
              p.sn, p.qn, p.lean)


def school(n=1, spread=.4, seed=0, **counts):
    """`n` of each kind (or clown=, mbuna=, discus=, ryukin=), side by side in open water."""
    r = rows(**(counts or dict(clown=n, mbuna=n, discus=n, ryukin=n)))
    L = np.concatenate([np.full(k["count"], k["length"]) for k in r])
    X = np.zeros((len(L), 3))
    X[:, 0] = spread * np.arange(len(L))
    return FN.Bodies(r, L, X, np.zeros(len(L)), seed, own={"ryukin": Ryukin})
