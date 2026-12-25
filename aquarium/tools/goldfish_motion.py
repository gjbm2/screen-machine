"""The goldfish tank's one thing that matters, moving: a short-tailed ryukin that browses gravel, turns on the spot, waddles off and stops.
The roughest PHYSICAL model of it, in one file, and the grey clip through both real TVs. No Unreal, no card.

    aquarium/tools/builder_cpu.sh python -m aquarium.tools.goldfish_motion prims                 # what each fin stroke does, from rest (the check)
    aquarium/tools/builder_cpu.sh python -m aquarium.tools.goldfish_motion count [seconds]       # run the world, keep its track, print what the fish did
    aquarium/tools/builder_cpu.sh python -m aquarium.tools.goldfish_motion chatter               # do its reflexes shiver? (they must not)
    aquarium/tools/builder_cpu.sh python -m aquarium.tools.goldfish_motion still OUT.jpg T       # both TVs at second T of the kept track
    aquarium/tools/builder_cpu.sh python -m aquarium.tools.goldfish_motion clip OUT.mp4 [T0|best] [SECONDS] [PIXELS a TV] [FPS]      # both TVs, life size
    aquarium/tools/builder_cpu.sh python -m aquarium.tools.goldfish_motion piece OUT.mp4 [T0|best] [SECONDS] [WIDE m] [PIXELS] [FPS] [FISH]   # a piece of one TV
    aquarium/tools/builder_cpu.sh python -m aquarium.tools.goldfish_motion compare OUT.jpg       # the film's twelve frames above ours, same spacing
    aquarium/tools/builder_cpu.sh python -m aquarium.tools.goldfish_motion round DIR             # that, three close strips and three TV stills
    aquarium/tools/builder_cpu.sh python -m aquarium.tools.goldfish_motion strip OUT.jpg T0 T1 [fps] [fish]
(SCENE_FILM_SS=1 in front draws at single size: for judging.)

Nothing here sets where a fish is or how fast it goes (owner, 24 Dec: animals "ONLY propel from body movements"). The physics is the shared
aquarium/service/world/swim.py, imported. A ryukin is a stiff egg: the body does not bend. What moves is

- two side (pectoral) fins: paddles that row. Each sweeps to and fro on its shoulder; on the power half of the stroke the blade is broadside to
  its own path, on the way back it is feathered (edge on). Which way the power half goes (back, forward, down, up) is the force the fish wants
  from that fin. They never stop: with nothing wanted they flutter half feathered and push nowhere;
- a short double tail on a stalk, held high: two fans hung like a tent, top edges together, lower edges spread. The stalk swings; the fan trails
  behind the stalk (it is soft) and opens and closes a little. Even beats push the fish along. One quick wide swing turns it about its own middle:
  the fan holds the water, the tail stays bent while the body comes round, and its limp way back stops the turn;
- the top fin, a sail, and the belly fins, fixed plates: they steady it. (The top fin's lean and the ripple of the fans' edges are drawn only: they push on nothing.)
- the gas in the two chambers of its swim bladder, moved forward or back: that holds the nose-down hang, as in a real goldfish.

`Ryukin` cuts that shape into swim.py's pieces each step (the adapter). `Fins` is the reflexes: from what the fish wants (a heading, a speed, a
tilt, a height over the gravel) to strokes. `Mind` is the urges, each with its own clock: browse a patch, move on, look out at its own front
glass, hang. Nothing knows of the viewer, the TVs or the room. Where the fish ends up is the water's answer.

Numbers: sizes from the view's note and photographs; rates from the film (aquarium/handover/goldfish.md, F); masses, drags and gains are GUESSES
from the shape, each one a named number below. Drawing: aquarium/tools/scene_film.py's own routines, into goldfish_sketch.py's grey tanks.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

from aquarium.service.world import swim as W
from aquarium.tools import goldfish_sketch as S

RHO = 1000.0                  # fresh water
L0 = 0.115                    # metres, snout to the tail's root (the note: 11.5 cm of body)
DT = 1 / 120                  # a step; four to a frame of the clip
FPS = 30

# ------------------------------------------------------------------------------------------------------------ the shape (body lengths)

# measured off the film at 5:08 (browsing, side-on, on a grid of body lengths laid along the line from the snout to the tail's root): a blunt head that
# slopes away under the eye, the hump standing up abruptly behind it, a ball of a belly, and the tail set on the ball's upper back corner
_S = np.array([0, .03, .06, .13, .19, .27, .30, .34, .39, .49, .60, .72, .80, .85, .90, .95, 1.0])
_TOP = np.array([.03, .055, .08, .115, .14, .165, .20, .27, .315, .355, .388, .375, .335, .295, .24, .17, .08])
_BOT = np.array([-.06, -.115, -.17, -.295, -.40, -.485, -.51, -.535, -.555, -.575, -.58, -.55, -.50, -.42, -.27, -.15, -.10])
_WID = np.array([.045, .085, .115, .16, .19, .22, .23, .25, .272, .295, .30, .29, .255, .22, .165, .10, .045])      # half the width, from behind and face-on
_G = np.linspace(0, 1, 201)


def _soft(v):
    f = np.interp(_G, _S, v)
    k = np.hanning(13) / np.hanning(13).sum()
    g = np.convolve(np.pad(f, 6, mode="edge"), k, mode="valid")
    w = np.clip(np.minimum(_G, 1 - _G) / .05, 0, 1)                                  # the ends stay as given
    return f + (g - f) * w


_TOPG, _BOTG, _WIDG = _soft(_TOP), _soft(_BOT), _soft(_WID)
top = lambda s: np.interp(s, _G, _TOPG)
bot = lambda s: np.interp(s, _G, _BOTG)
wid = lambda s: np.interp(s, _G, _WIDG)

STATIONS = np.array([.08, .28, .50, .72, .92])              # the body's pieces
_EDGES = np.array([0, .17, .39, .61, .83, 1.0])
STALK = .88                   # where the tail's stalk begins to bend: it is very short; the ball itself never bends
TAIL_LEN = .56                # the fan's length, root to the tips of its lobes
TAIL_UP = np.radians(-8)      # the tail's own line against the body's. The fan spreads up and down from it
FAN = np.radians(64)          # half the fan's angle, fully open: nearly as tall as the body
SPLAY = np.radians(28)        # the pieces' lean: the two fans hang like a tent, top edges together, lower edges spread to the sides
FLARE = np.radians(18)        # and they open outward from the tail's own line
TAIL_AT = np.array([1 / 6, 1 / 2, 5 / 6])
PEC_AT = (.225, -.38, .38)    # a shoulder: out, up, along (s)
PEC_LEN, PEC_WIDE = .29, .25
PEC_REST = (np.radians(38), np.radians(-30))                 # swept back, drooping
PELVIC_AT = (.11, -.50, .60)
PELVIC_LEN, PELVIC_WIDE = .33, .28
PELVIC_WAY = lambda sg: (sg * .40, -.55, .73)                 # out, down and back, like feet
DORSAL_AT, DORSAL_HIGH, DORSAL_LONG = .48, .27, .50          # the top fin's front, its height, its foot's length
PER = len(STATIONS) + 1 + 2 + 2 * len(TAIL_AT) + 4           # body, top fin, belly fins, tail, side fins
_B, _D, _PV, _T, _P = 0, 5, 6, 8, 14                         # where each group starts

# ------------------------------------------------------------------------------------------------------------ the kind's numbers

KIND = {
    # the body in the water (GUESSES from the shape)
    "axial": .25,             # water it carries along its own length, as a share of its mass (a round body; swim.py's strips carry none)
    "side": .50,              # more of it sideways
    "vert": .25,              # and up and down
    "cross": 1.0,             # cross-flow drag of the body
    "drag": .40,              # drag along itself, on its frontal area: blunt, fins out
    "metacentre": .009,       # body lengths: buoyancy above weight (the swim bladder lies high, the belly's fat low). The film's fish hangs upright and
                              # rocks back within a second or so of a flick; .009 of a body length rocks at about that rate
    "gas": (.55, 1.0),        # seconds to shift gas between the two chambers of its swim bladder, and the most of its righting moment that tips it. A
                              # goldfish sets its tilt so (front and rear chamber, a valve between them); its fins then only trim
    "tail_round": .35,        # a short broad fan carries less water than a long strip as tall, and the two fans share it
    "tail_drag": .7,          # each fan stands half in the other's lee
    "edge": .6,               # swim.py: the theory overstates the pull at a trailing edge
    "plate": 1.2,             # a fin broadside to its path
    "bend": (.03, .11),       # seconds: how far the fan trails its stalk (radians per radian a second): held stiff (a turn), let go soft (a push)
    "root": .6,               # the share of that trail taken at the fan's root, where it joins the stalk; the rest is its curve to the tip
    "trail_most": 1.0,        # radians: the most it trails
    "tail_lift": 2.0,         # the slanted fan's lift slope per radian (a short broad plate): what makes a trailing fan scull
    # the strokes
    "pec_idle": (np.radians(26), 2.1),          # sweep each way, beats a second: half feathered both ways, it pushes nowhere (the film: never still)
    "pec_work": (np.radians(40), 4.3),          # rowing hard
    "pec_power": .40,         # the share of a beat that is the power half
    "tail_idle": (np.radians(11), 1.25),
    "tail_push": (np.radians(45), 7.5),         # setting off, flat out: a burst of quick wide flicks (in the film the fan is a blur); it eases as the speed comes
    "hold": .6,               # the most of its tail's push it uses without going anywhere (against its own side fins, to tip itself)
    "couple": .8,             # how hard the side fins back-paddle (below its middle) against the tail to tip its nose down, and row to lift it
    "tail_turn": (np.radians(82), .10, .22, .40, .0),   # the swing that turns it on the spot: how far to the turn's side, seconds out (quick, fan open and
                                                # stiff), the longest it stays bent there while the body comes round (a bent fan slips edge on through the turn; a straight one
                                                # brakes it), seconds back (limp: that brakes what turn is left), and how far past the middle it winds back, as a share
    "open_idle": .84, "open_shut": .60,       # (the film: it never closes to a blade, not even as it swings back)
    # the reflexes (what a full wish is)
    "u_full": .05, "w_full": .03,               # m/s of error that asks everything of the fins
    "turn_full": .30, "turn_dead": .10,         # radians of heading error: a full turning swing; none at all
    "turn_on": .50, "turn_off": .16,            # radians: off its heading by more than the first it turns by its tail, until it will be within the second
    "lead": .22,              # seconds it looks ahead along its own turning
    "flick_full": .9,         # radians off its heading that take the whole swing
    "flick_on": .5,           # of a full turn wish: above this it turns by flicks, below by its side fins and a rudder
    "p_yaw": 1.6, "d_yaw": .30, "p_pitch": 3.0, "d_pitch": .35, "p_roll": 2.5, "d_roll": .30, "lean": 1.2, "lean_most": .75, "climb": 2.0,
    # the habits (F: measured from the film; N: the research note's guess)
    "cruise": .17,            # m/s it wants between patches; it reaches about 1.3 body lengths a second (F)
    "browse": (5.0, 11.0),    # seconds on one patch (F)
    "nose_down": (np.radians(20), np.radians(35)),          # (F)
    "low": .084, "level": .098,                 # metres: its middle above the gravel, browsing and travelling (its belly hangs 6.3 cm below that)
    "peck_at": (np.radians(44), np.radians(58)), "peck_low": .064, "peck_for": (.5, 1.0),        # lips to the grains: tipped steeply, for this long
    "hop": (.4, 1.5, 1.5, 4.0, .6),             # body lengths to the next patch: near from..to, far from..to, the share that are near
    "look": (3.0, 6.0), "hang": (2.0, 5.0),
    "urges": {"browse": .64, "look": .14, "hang": .12, "roam": .10},
    "again": (5.0, 14.0),     # seconds between the times a browsing fish turns on the spot to a new side of its patch (F: a quarter turn, then on)
    "trim": .5,               # a second: how fast it leans further into a tilt it is not reaching
    "mouth": 2.5,             # a second, when it works its mouth (F)
    "peck": (2.0, 6.0),       # seconds between pecks
}

# ------------------------------------------------------------------------------------------------------------ the adapter


def _unit(a):
    return a / np.maximum(np.sqrt((a * a).sum(-1, keepdims=True)), 1e-12)


def beat(p, d):
    """A stroke that goes out in the share `d` of a beat and comes back in the rest: -1..1, still at both ends. And how far into the return (0..1 blend)."""
    p = p % 1.0
    out = p < d
    w = np.where(out, -np.cos(np.pi * p / d), np.cos(np.pi * (p - d) / (1 - d)))
    e = .07                                                    # the blade turns over about each end of the stroke
    back = np.clip((p - d) / e + .5, 0, 1) * np.clip((1 - p) / e + .5, 0, 1) + np.clip(.5 - p / e, 0, 1)
    back = np.clip(back, 0, 1)
    return w, back * back * (3 - 2 * back)


class Ryukin:
    """`n` ryukins in pieces[at]. The pose: `az`, `el`, `feather` (n, 2): each side fin's sweep back, lift, and how far its blade is turned edge
    on to its stroke `way` (n, 2: the stroke's direction in sweep-and-lift); `swing`, `trail`: the tail stalk's angle and the fan's bend behind it;
    `open`: the fan; `lean`: swim.py's lean of the fan; `mouth`. shape() writes this step's pieces from it."""

    def __init__(self, pieces: W.Pieces, at: slice, n=1, metres=L0, kind=KIND):
        self.p, self.at, self.n, self.L, self.k = pieces, at, n, metres, kind
        L = metres
        ds = np.diff(_EDGES) * L
        tall, wide = (top(STATIONS) - bot(STATIONS)) * L, 2 * wid(STATIONS) * L
        fine = np.diff(_G).mean() * L
        vol = (np.pi / 4 * (top(_G) - bot(_G)) * 2 * wid(_G)).sum() * L * L * fine
        self.mass = RHO * vol
        share = np.array([(np.pi / 4 * (top(g) - bot(g)) * 2 * wid(g)).sum() for g in (_G[(_G >= a) & (_G < b + 1e-9)] for a, b in zip(_EDGES[:-1], _EDGES[1:]))])
        share = share / share.sum()
        f = {x: np.zeros(PER) for x in W.Pieces.FIELDS}
        b = slice(_B, _B + len(STATIONS))
        f["mu"][b] = self.mass * share * (1 + kind["axial"])
        strip_n, strip_b = RHO * np.pi / 4 * tall ** 2 * ds, RHO * np.pi / 4 * wide ** 2 * ds
        round_n = (kind["side"] - kind["axial"]) * self.mass / strip_n.sum()
        round_b = max(kind["vert"] - kind["axial"], 0.0) * self.mass / strip_b.sum()
        f["mn"][b], f["mb"][b] = round_n * strip_n, round_b * strip_b
        f["kn"][b] = .5 * RHO * kind["cross"] * tall * ds
        f["kb"][b] = .5 * RHO * kind["cross"] * wide * ds
        front = np.pi / 4 * (tall * wide).max()
        f["kt"][b] = .5 * RHO * kind["drag"] * front * ds / ds.sum()
        lost = lambda m: np.concatenate([np.maximum(m[:-1] - m[1:], 0), m[-1:]])
        f["sn"][b] = lost(round_n * RHO * np.pi / 4 * tall ** 2)
        f["sb"][b] = lost(round_b * RHO * np.pi / 4 * wide ** 2)
        f["iroll"][b] = self.mass * share * (tall ** 2 + wide ** 2) / 16
        f["kroll"][b] = .5 * RHO * kind["cross"] * tall ** 4 / 32 * ds
        # the top fin: a sail
        hd, cd = DORSAL_HIGH * L, DORSAL_LONG * L
        f["mn"][_D] = .5 * RHO * np.pi / 4 * hd ** 2 * cd
        f["kn"][_D] = .5 * RHO * kind["plate"] * hd * cd * .8
        f["ln"][_D] = .5 * RHO * 2.0 * hd * cd * .8
        f["kt"][_D] = .5 * RHO * .02 * 2 * hd * cd
        # the belly fins
        ap = PELVIC_LEN * PELVIC_WIDE * .6 * L * L
        f["kn"][_PV:_PV + 2] = .5 * RHO * kind["plate"] * ap
        f["mn"][_PV:_PV + 2] = .5 * RHO * np.pi / 4 * (PELVIC_WIDE * L) ** 2 * PELVIC_LEN * L
        f["ln"][_PV:_PV + 2] = .5 * RHO * 1.5 * ap
        # the tail, fully open: three pieces along each fan
        self.span1 = 2 * TAIL_AT * TAIL_LEN * L * np.sin(FAN)
        dst = TAIL_LEN * L / len(TAIL_AT)
        tail = {x: np.zeros(len(TAIL_AT)) for x in ("mn", "kn", "kt", "sn", "qn", "ln")}
        tail["mn"] = kind["tail_round"] * RHO * np.pi / 4 * self.span1 ** 2 * dst
        tail["kn"] = .5 * RHO * kind["plate"] * kind["tail_drag"] * self.span1 * dst
        tail["kt"] = .5 * RHO * .02 * 2 * self.span1 * dst
        tail["ln"] = .5 * RHO * kind["tail_lift"] * kind["tail_drag"] * self.span1 * dst
        tail["sn"][-1] = kind["tail_round"] * RHO * np.pi / 4 * self.span1[-1] ** 2
        tail["qn"][-1] = kind["edge"] * tail["sn"][-1]
        self.tail1 = {x: np.tile(v, 2) for x, v in tail.items()}
        # the side fins: two pieces along each blade
        for j, (at_, w_) in enumerate(((.40, .15), (.80, .21))):
            a = PEC_LEN * L / 2 * w_ * L
            for side in (0, 1):
                i = _P + 2 * side + j
                f["kn"][i] = .5 * RHO * kind["plate"] * a
                f["mn"][i] = RHO * np.pi / 4 * (w_ * L) ** 2 * PEC_LEN * L / 2 * .6
                f["kt"][i] = .5 * RHO * .02 * 2 * a
        self.fields = f
        for x in W.Pieces.FIELDS:
            getattr(pieces, x)[at] = np.tile(f[x], n)
        self.rows = np.arange(len(pieces.owner))[at].reshape(n, PER)
        self.tall, self.wide = tall, wide
        self.az = np.tile(PEC_REST[0], (n, 2))
        self.el = np.tile(PEC_REST[1], (n, 2))
        self.way = np.zeros((n, 2))
        self.feather = np.full((n, 2), np.pi / 4)
        self.swing, self.trail, self.lean, self.mouth = np.zeros(n), np.zeros(n), np.zeros(n), np.zeros(n)
        self.sail, self.wave = np.zeros(n), np.zeros(n)        # the top fin's lean to a side (radians), and the beat's phase for the ripple down the fans: drawn only
        self.open = np.full(n, kind["open_idle"])
        self.shape()

    # -- the parts' places in the body's frame (x right, y up, z to the tail; metres). Used by the pieces and by the drawn mesh alike.

    def pec(self):
        """Each side fin: (shoulder, along the blade, the blade's normal, across the blade), each (n, 2, 3); side 0 is the left."""
        sg = np.array([-1.0, 1.0])[None]
        az, el = self.az, self.el
        ca, sa, ce, se = np.cos(az), np.sin(az), np.cos(el), np.sin(el)
        a = np.stack([sg * ce * ca, se, ce * sa], -1)
        e_az = np.stack([-sg * sa, 0 * sa, ca], -1)
        e_el = np.stack([-sg * se * ca, ce, -se * sa], -1)
        m = _unit(np.cos(self.way)[..., None] * e_az + np.sin(self.way)[..., None] * e_el)       # the way the blade's tip is going on the power half
        c = np.cross(a, m)
        nrm = np.cos(self.feather)[..., None] * m + np.sin(self.feather)[..., None] * c
        hinge = np.stack([sg * PEC_AT[0], 0 * sg + PEC_AT[1], 0 * sg + PEC_AT[2] - .5], -1) * self.L + 0 * a
        return hinge, a, nrm, np.cross(nrm, a)

    def tail_line(self, along):
        """The tail's middle line at `along` (m,) metres behind where the stalk begins to bend: place, its own direction, its own side, its up;
        each (n, m, 3). The stalk bends as an arc to the swing's angle (and the fan's root share of the trail); the fan curves on by the rest."""
        stalk, T = (1 - STALK) * self.L, TAIL_LEN * self.L
        grid = np.linspace(0, stalk + T, 49)
        al, be = (self.swing + self.k["root"] * self.trail)[:, None], ((1 - self.k["root"]) * self.trail)[:, None]
        angle = lambda a: al * np.clip(a / stalk, 0, 1)[None] + be * (np.clip(a - stalk, 0, None) / T)[None]
        gg = angle(grid)
        step = grid[1]
        run = lambda q: np.concatenate([np.zeros((self.n, 1)), np.cumsum((q[:, 1:] + q[:, :-1]) / 2, 1)], 1) * step
        xs, zs = run(np.sin(gg)), run(np.cos(gg))
        x = np.stack([np.interp(along, grid, xs[i]) for i in range(self.n)])
        z = np.stack([np.interp(along, grid, zs[i]) for i in range(self.n)])
        g = angle(along)
        side0, axis0, up = np.array([1.0, 0, 0]), np.array([0, np.sin(TAIL_UP), np.cos(TAIL_UP)]), np.array([0, np.cos(TAIL_UP), -np.sin(TAIL_UP)])
        root = np.array([0, 0.0, STALK - .5]) * self.L
        place = root + x[..., None] * side0 + z[..., None] * axis0
        t = np.sin(g)[..., None] * side0 + np.cos(g)[..., None] * axis0
        s = np.cos(g)[..., None] * side0 - np.sin(g)[..., None] * axis0
        return place, t, s, np.broadcast_to(up, t.shape)

    def fan(self, r_, x, sign):
        """Points of one fan (sign -1 left, 1 right): `r_` metres out from its root along a ray, `x` the ray (-1 its lowest, 1 its highest), the fan
        open as it is. The top edges stand together at the middle, the lower edges spread to the sides: a tent. (n, m, 3)."""
        from aquarium.service.world.goldfish_body import FLARE_OUT, HANG_OUT
        th = x[None] * (self.open * FAN)[:, None]
        along, up_ = r_[None] * np.cos(th), r_[None] * np.sin(th)
        low = (1 - x) / 2
        wide = (r_[None] * (.06 + HANG_OUT * low ** 1.2)[None] + along * FLARE_OUT * low[None]) * (.35 + .65 * self.open)[:, None]      # a butterfly: out and down, and outward going back
        out = np.empty((self.n, len(r_), 3))
        for i in range(self.n):
            place, t, s, up = self.tail_line((1 - STALK) * self.L + along[i])
            out[i] = place[i] + up[i] * up_[i][:, None] + sign * s[i] * wide[i][:, None]
        return out

    def shape(self):
        n, L = self.n, self.L
        r, t, nn, b = (np.zeros((n, PER, 3)) for _ in range(4))
        t[:, :, 2], nn[:, :, 0], b[:, :, 1] = 1, 1, 1
        r[:, _B:_B + 5] = np.stack([0 * STATIONS, (top(STATIONS) + bot(STATIONS)) / 2, STATIONS - .5], 1) * L
        r[:, _D] = np.array([0, top(.62) + DORSAL_HIGH * .45, DORSAL_AT + DORSAL_LONG * .5 - .5]) * L
        for side, sg in ((0, -1.0), (1, 1.0)):
            a = _unit(np.array(PELVIC_WAY(sg)))
            r[:, _PV + side] = (np.array([sg * PELVIC_AT[0], PELVIC_AT[1], PELVIC_AT[2] - .5]) + a * PELVIC_LEN * .5) * L
            nv = _unit(np.cross(a, [0, 0, 1.0]))
            b[:, _PV + side], nn[:, _PV + side], t[:, _PV + side] = a, nv, np.cross(nv, a)
        # the tail
        place, tl, sl, up = self.tail_line(np.array([(STATIONS[-1] - STALK) * L]))          # the stalk's own piece swings with it
        r[:, _B + 4], t[:, _B + 4], nn[:, _B + 4], b[:, _B + 4] = place[:, 0], tl[:, 0], sl[:, 0], up[:, 0]
        along = TAIL_AT * TAIL_LEN * L
        place, tl, sl, up = self.tail_line((1 - STALK) * L + along)
        for side, sg in ((0, -1.0), (1, 1.0)):
            i = slice(_T + 3 * side, _T + 3 * side + 3)
            r[:, i] = place + sg * sl * (along[None] * np.tan(FLARE))[..., None]
            tt = _unit(tl + sg * np.tan(FLARE) * sl)                         # along the fan, opened outward
            bb = np.cos(SPLAY) * up - sg * np.sin(SPLAY) * sl                # up the fan's own face
            bb = _unit(bb - (bb * tt).sum(-1, keepdims=True) * tt)
            b[:, i], t[:, i], nn[:, i] = bb, tt, np.cross(bb, tt)
        # the side fins
        hinge, a, nrm, across = self.pec()
        for side in (0, 1):
            for j, at_ in enumerate((.40, .80)):
                i = _P + 2 * side + j
                r[:, i] = hinge[:, side] + a[:, side] * at_ * PEC_LEN * L
                b[:, i], nn[:, i], t[:, i] = a[:, side], nrm[:, side], across[:, side]
        p = self.p
        p.r[self.at], p.t[self.at], p.n[self.at], p.b[self.at] = (x.reshape(-1, 3) for x in (r, t, nn, b))
        # the fan's size in the water follows how far it is open
        k = np.sin(self.open * FAN) / np.sin(FAN)
        rows = self.rows[:, _T:_T + 6]
        p.mn[rows], p.kn[rows], p.kt[rows] = self.tail1["mn"] * k[:, None] ** 2, self.tail1["kn"] * k[:, None], self.tail1["kt"] * k[:, None]
        p.sn[rows], p.qn[rows], p.ln[rows] = self.tail1["sn"] * k[:, None] ** 2, self.tail1["qn"] * k[:, None] ** 2, self.tail1["ln"] * k[:, None]
        p.lean[rows] = self.lean[:, None]


# ------------------------------------------------------------------------------------------------------------ the reflexes

def wrap(a):
    return (a + np.pi) % (2 * np.pi) - np.pi


class Fins:
    """What a ryukin does with its fins to get what it wants. In, each (n,): `head` (radians, 0 = away from the front glass, positive to the
    right; nan: no heading wanted), `u` (m/s along its nose), `pitch` (radians, nose up), `high` (metres: its middle above the gravel), `work`
    (0..1: how hard it works its mouth). Out: the pose of its `Ryukin`. sense(), then act().

    How each is done:
    - going along: even tail beats, and the side fins row back; too fast or wanting to stop, the side fins row forward (they are its brakes and
      its reverse) and the tail falls back to an idle wave;
    - turning: one quick wide swing of the open, stiffened fan to the side it turns to; it stays bent there while the body comes round (bent, the fan
      slips through the turn edge on; straight, it would brake it); then it comes back limp, which stops what turn is left; again if it is still off; the side fins row opposite ways; going along, the fan held a little to that side is a rudder;
    - tilt: the hang itself is gas moved between the two chambers of its swim bladder (slow, `gas`); its fins trim it and tip it quickly:
      its side fins sit below its middle, so paddling back with them tips its nose down, and the tail's push holds it in place against
      them (measured in `prims`: the head-down hang of a browsing goldfish, tail waving, side fins back-pedalling, is this couple); rowing lifts
      the nose. The tail fan also leans as it sweeps, which lifts or presses the tail (swim.py's lean);
    - height: the side fins' power half goes down (lifts) or up; roll is held by the two side fins against each other. It is rocked by every
      tail swing all the same.
    """

    def __init__(self, body: Ryukin, seed=0):
        self.b, self.k = body, body.k
        n = body.n
        rng = np.random.default_rng([seed, 3])
        self.pp, self.tp = rng.uniform(0, 1, n), rng.uniform(0, 1, n)
        self.wish = np.zeros((n, 2, 2))                       # each side fin's wanted push: along the nose, up
        self.amp_t = np.full(n, self.k["tail_idle"][0])
        self.hz_t = np.full(n, self.k["tail_idle"][1])
        self.bias, self.swing_was = np.zeros(n), np.zeros(n)
        self.fl_on, self.fl_way, self.fl_side = np.zeros(n, bool), np.ones(n), np.ones(n)        # a turning flick: under way, out (1), staying bent (0) or back (-1), to which side
        self.fl_from, self.fl_to, self.fl_t, self.fl_T, self.fl_mix, self.fl_at = np.zeros(n), np.zeros(n), np.zeros(n), np.ones(n), np.zeros(n), np.zeros(n)
        self.head, self.u, self.pitch, self.high, self.work = np.full(n, np.nan), np.zeros(n), np.zeros(n), np.full(n, self.k["level"]), np.zeros(n)
        self.t = 0.0
        self.trim, self.pitch_was = np.zeros(n), np.zeros(n)
        self.gas, self.righting = np.zeros(n), body.mass * W.G * self.k["metacentre"] * body.L      # the bladder's tipping couple now, newton metres, nose up
        self.turning, self.rates, self.vel = np.zeros(n, bool), None, None
        self.mp, self.own = rng.uniform(0, 1, n), rng.uniform(0, 6.28, n)
        self.cmd = {}

    def sense(self, swim: W.Swim, who, ground, dt=DT):
        """`ground` (n,): the gravel's height under each fish (it sees it)."""
        R, xi = swim.R[who], swim.xi[who]
        self.fwd, self.upb = -R[:, :, 2], R[:, :, 1]
        self.yaw = np.arctan2(self.fwd[:, 0], -self.fwd[:, 2])
        self.tilt = np.arcsin(np.clip(self.fwd[:, 1], -1, 1))
        self.roll = np.arcsin(np.clip(R[:, 1, 0], -1, 1))
        raw = np.einsum("fji,fj->fi", R, xi[:, 3:])          # about its own right (nose up), up (to the left), tail (right side up)
        q = min(dt / W.LAG, 1.0)                               # felt a little late: a reflex to the very last step's rate would chatter
        self.rates = raw if self.rates is None else self.rates + (raw - self.rates) * q
        self.vel = xi[:, :3].copy() if self.vel is None else self.vel + (xi[:, :3] - self.vel) * q
        self.over = swim.X[who][:, 1] - ground
        self.speed = np.einsum("fi,fi->f", self.vel, self.fwd)

    def couple(self, swim, who, push):
        """The bladder's shifted gas: a little more lift under the front of the body and as much less under the rear, or the other way."""
        b = self.b
        f = self.gas / ((STATIONS[3] - STATIONS[1]) * b.L)
        push[b.rows[:, _B + 1], 1] += f
        push[b.rows[:, _B + 3], 1] -= f
        return push

    def act(self, dt):
        b, k, n = self.b, self.k, self.b.n
        self.t += dt
        flat = _unit(self.fwd * [1, 0, 1])
        want = flat * self.u[:, None]
        want[:, 1] = np.clip(k["climb"] * (self.high - self.over), -.04, .04)
        err = want - self.vel
        fa = np.einsum("fi,fi->f", err, self.fwd) / k["u_full"]
        fv = np.einsum("fi,fi->f", err, self.upb) / k["w_full"]
        off = np.where(np.isnan(self.head), 0.0, wrap(self.head - self.yaw))
        right = -self.rates[:, 1]
        ahead = off - k["lead"] * right                        # where it will be pointing shortly, as fast as it is turning: it stops flicking in time
        self.turning = np.where(self.turning, np.abs(ahead) > k["turn_off"], np.abs(off) > k["turn_on"])      # the tail turns it; small corrections are the side fins'
        turn = np.clip(np.sign(ahead) * np.maximum(np.abs(ahead) - k["turn_dead"], 0) / k["turn_full"], -1, 1) * self.turning
        going = (self.u > .03) & (np.abs(off) < .7)
        self.trim = np.clip(self.trim + k["trim"] * (self.pitch - self.tilt) * dt, -.35, .35)
        gas = np.clip(np.sin(self.pitch) + self.trim, -k["gas"][1], k["gas"][1]) * self.righting
        self.gas += (gas - self.gas) * min(dt / k["gas"][0], 1)
        tip = k["p_pitch"] * (self.pitch - self.tilt) - k["d_pitch"] * self.rates[:, 0]
        pair = np.clip(k["couple"] * tip, -1, 1)               # nose down: the side fins paddle back, and the tail holds the fish in place against them
        thrust = np.where(going, np.clip(fa, 0, 1), np.clip(fa + .5 * np.maximum(-pair, 0), 0, k["hold"]))
        twist = np.clip(k["p_yaw"] * off - k["d_yaw"] * right, -1, 1)
        level = np.clip(k["p_roll"] * self.roll + k["d_roll"] * self.rates[:, 2], -1, 1)
        px, py = np.clip(np.clip(fa, -1, 1) * (1 - .6 * thrust) + pair, -1, 1), fv + .5 * tip       # going along, the tail does the work and the side fins trim
        wish = np.stack([np.stack([px + twist, py + level], 1), np.stack([px - twist, py - level], 1)], 1)     # left, right
        big = np.linalg.norm(wish, axis=2, keepdims=True)
        wish = wish / np.maximum(big, 1.0)
        self.wish += (wish - self.wish) * min(dt / .08, 1)
        self.cmd = {"thrust": thrust, "turn": turn, "fa": fa, "fv": fv, "tip": tip, "off": off}
        # the side fins
        g = np.minimum(np.linalg.norm(self.wish, axis=2), 1.0)
        fresh = g > .05
        b.way = np.where(fresh, np.arctan2(-self.wish[:, :, 1], self.wish[:, :, 0]), b.way)
        amp = k["pec_idle"][0] + (k["pec_work"][0] - k["pec_idle"][0]) * g
        hz = k["pec_idle"][1] + (k["pec_work"][1] - k["pec_idle"][1]) * g.max(1)
        self.pp += hz * dt
        w, back = beat(np.stack([self.pp, self.pp + .5], 1), k["pec_power"])                    # they scull one after the other
        b.az = PEC_REST[0] + amp * w * np.cos(b.way)
        b.el = np.clip(PEC_REST[1] + amp * w * np.sin(b.way), -1.2, .5)
        soft = (1 - g) * np.pi / 4
        b.feather = soft + (np.pi / 2 - 2 * soft) * back
        # the tail
        hard = np.abs(turn) * (1 - thrust)
        mix = lambda j: k["tail_idle"][j] + (k["tail_push"][j] - k["tail_idle"][j]) * thrust
        self.amp_t += (mix(0) - self.amp_t) * min(dt / .10, 1)
        self.hz_t += (mix(1) - self.hz_t) * min(dt / .10, 1)
        self.tp += self.hz_t * dt
        self.bias += (.30 * turn * thrust - self.bias) * min(dt / .15, 1)                        # going along, the fan held a little to the turn's side: a rudder
        w, _ = beat(self.tp, .5)
        even = self.bias + self.amp_t * w
        # the turning flick: out to the turn's side quickly with the fan open and stiff, back slowly past the middle with it shut and limp, again
        far, t_out, t_hold, t_back, wind = k["tail_turn"]
        wanted = hard > k["flick_on"]
        reach = np.zeros(n)
        for i in range(n):
            if not self.fl_on[i]:
                if not wanted[i]:
                    continue
                self.fl_on[i], self.fl_way[i], self.fl_side[i] = True, 1.0, np.sign(turn[i])
                reach[i] = far * min(abs(ahead[i]) / k["flick_full"], 1.0)                        # a small turn takes a small flick
                self.fl_from[i], self.fl_to[i], self.fl_t[i] = b.swing[i], self.fl_side[i] * reach[i], 0.0
                self.fl_T[i] = max(t_out * abs(self.fl_to[i] - self.fl_from[i]) / (far * (1 + wind)), .05)
            self.fl_t[i] += dt
            x = min(self.fl_t[i] / self.fl_T[i], 1.0)
            self.fl_at[i] = self.fl_from[i] + (self.fl_to[i] - self.fl_from[i]) * (1 - np.cos(np.pi * x)) / 2
            if self.fl_way[i] == 0 and (abs(right[i]) < .8 or not self.turning[i]):               # bent, and the turn is over or has died away: let go
                x = 1.0
            if x >= 1:
                if self.fl_way[i] > 0:                                                            # out: now stay bent
                    self.fl_way[i], self.fl_from[i], self.fl_t[i], self.fl_T[i] = 0.0, self.fl_to[i], 0.0, t_hold
                elif self.fl_way[i] == 0:                                                         # now back, past the middle if there is more turning to do
                    self.fl_way[i], self.fl_from[i], self.fl_t[i], self.fl_T[i] = -1.0, self.fl_to[i], 0.0, t_back
                    reach[i] = far * min(abs(ahead[i]) / k["flick_full"], 1.0)
                    self.fl_to[i] = -self.fl_side[i] * reach[i] * wind if wanted[i] else 0.0
                elif wanted[i]:
                    self.fl_way[i], self.fl_side[i] = 1.0, np.sign(turn[i])
                    reach[i] = far * min(abs(ahead[i]) / k["flick_full"], 1.0)
                    self.fl_from[i], self.fl_to[i], self.fl_t[i], self.fl_T[i] = self.fl_to[i], self.fl_side[i] * reach[i], 0.0, t_out
                else:
                    self.fl_on[i] = False
        self.fl_mix = np.clip(self.fl_mix + np.where(self.fl_on, 1, -1) * dt / .10, 0, 1)
        b.swing = self.fl_mix * self.fl_at + (1 - self.fl_mix) * even
        rate = (b.swing - self.swing_was) / dt
        self.swing_was = b.swing.copy()
        out, back = self.fl_mix * (self.fl_way >= 0), self.fl_mix * (self.fl_way < 0)
        soft = (k["bend"][0] + (k["bend"][1] - k["bend"][0]) * np.maximum(thrust, back)) * (1 - .7 * out)
        b.trail += (np.clip(-soft * rate, -k["trail_most"], k["trail_most"]) - b.trail) * min(dt / .05, 1)
        idle = k["open_idle"] * (1 + .22 * np.sin(2 * np.pi * .55 * self.t + self.own))
        aim = idle + (1 - idle) * np.maximum(thrust, out) - (idle - k["open_shut"]) * back
        b.open += (aim - b.open) * min(dt / .05, 1)
        b.lean += (np.clip(k["lean"] * tip, -k["lean_most"], k["lean_most"]) - b.lean) * min(dt / .2, 1)       # measured: a positive lean brings its nose up
        # the mouth: it pumps water all the time, wide when it is at the grains or at the glass
        self.mp += k["mouth"] * dt
        side = np.einsum("fi,fi->f", self.vel, np.cross(self.fwd, self.upb)) + (top(.62) + DORSAL_HIGH) * b.L * -self.rates[:, 2] - .12 * b.L * self.rates[:, 1]
        b.sail += (np.clip(-9.0 * side, -.6, .6) - b.sail) * min(dt / .12, 1)                    # limp: the water leans it over and it comes back
        b.wave = self.tp.copy()
        b.mouth = (.12 + .88 * self.work) * (.5 - .5 * np.cos(2 * np.pi * self.mp)) ** 1.5
        b.shape()


# ------------------------------------------------------------------------------------------------------------ the urges

class Mind:
    """One ryukin's habits, each with its own clock. It chooses what the fish wants (a heading, a speed, a tilt, a height, a patch of gravel
    in its tank); the reflexes turn that into strokes. It knows its tank (the gravel, the glass, where the gravel is open). Nothing else."""

    def __init__(self, tank: "Tank", seed, kind=KIND, L=L0):
        self.tank, self.k, self.L = tank, kind, L
        self.rng = np.random.default_rng([seed, 17])
        self.do, self.until, self.target, self.then, self.stage = "hang", self.rng.uniform(.5, 1.5), None, None, 0
        self.steep, self.tip, self.keep, self.dip_at, self.dip, self.since, self.high, self.turn_at = -.8, 0.0, np.nan, 0.0, 0.0, 0.0, kind["level"], 0.0
        self.t = 0.0

    def _patch(self, far=None):
        """A patch of open gravel a hop away: near most times, further sometimes."""
        k, r = self.k["hop"], self.rng
        for _ in range(40):
            near = r.uniform() < k[4] if far is None else not far
            d = (r.uniform(k[0], k[1]) if near else r.uniform(k[2], k[3])) * self.L
            a = r.uniform(0, 2 * np.pi)
            p = self.pos[[0, 2]] + d * np.array([np.sin(a), -np.cos(a)])
            if self.tank.open(p):
                return p
        return self.tank.anywhere(r)

    def _next(self):
        u, r = self.k["urges"], self.rng
        what = r.choice(list(u), p=np.array(list(u.values())) / sum(u.values()))
        if what == "hang":
            self.do, self.until, self.high = "hang", self.t + r.uniform(*self.k["hang"]), r.uniform(.10, .17)
            return
        if what == "look":                                    # to its own front glass, wherever along it the fish is
            self.target = np.array([np.clip(self.pos[0] + r.normal(0, .10), *self.tank.along), -(self.tank.front + .075)])
        else:
            self.target = self._patch(far=True if what == "roam" else None)
        self.do, self.then, self.stage, self.until = "go", "look" if what == "look" else "browse", 0, self.t + 9.0

    def think(self, dt, pos, yaw, speed):
        """-> head, u, pitch, high, work."""
        k, r = self.k, self.rng
        self.t += dt
        self.pos = pos
        if self.do == "go":
            to = self.target - pos[[0, 2]]
            far = float(np.hypot(*to))
            bearing = float(np.arctan2(to[0], -to[1]))
            off = abs(wrap(bearing - yaw))
            if self.stage == 0 and (off < .40 or far < .5 * self.L):
                self.stage = 1
            stop = .45 * self.L + .55 * max(speed, 0.0)                     # it lets go of the tail this far short and coasts in on its brakes
            if (self.stage == 1 and far < stop) or self.t > self.until:
                self.stage = 2
                self.since = self.t
            if self.stage == 2 and (abs(speed) < .03 or self.t - self.since > 1.2):
                self.do = self.then
                if self.do == "browse":
                    self.until, self.tip, self.keep = self.t + r.uniform(*k["browse"]), -r.uniform(*k["nose_down"]), yaw
                    self.dip_at, self.turn_at = self.t + r.uniform(*k["peck"]), self.t + r.uniform(*k["again"])
                else:
                    self.until = self.t + r.uniform(*k["look"])
            u = k["cruise"] if self.stage == 1 else 0.0
            return (bearing if far > .3 * self.L else np.nan), u, 0.0, k["level"], .15
        if self.t > self.until:
            self._next()
            return np.nan, 0.0, 0.0, k["level"], .15
        if self.do == "browse":                                # nose down over one patch, creeping, dipping at the grains
            if self.t > self.dip_at:
                self.dip = self.t + r.uniform(*k["peck_for"])
                self.dip_at, self.steep = self.dip + r.uniform(*k["peck"]), -r.uniform(*k["peck_at"])
            if self.t > self.turn_at:                          # to another side of the same patch
                self.keep = float(wrap(self.keep + r.choice([-1.0, 1.0]) * r.uniform(.6, 1.7)))
                self.turn_at = self.t + r.uniform(*k["again"])
            if abs(wrap(self.keep - yaw)) > .35:               # it lifts its nose to turn
                return self.keep, 0.0, .5 * self.tip, k["low"] + .006, .5
            if self.t < self.dip:                              # a peck
                return self.keep, .012, self.steep, k["peck_low"], 1.0
            return self.keep, .003, self.tip, k["low"], .75
        if self.do == "look":                                  # facing out, low
            return np.pi, 0.0, -.15, k["low"] + .004, 1.0
        return np.nan, 0.0, 0.0, self.high, .15                # hanging


# ------------------------------------------------------------------------------------------------------------ the tanks

OPEN = {     # where the gravel is open, as shares of the tank's inside (from its left end, back from its front glass): goldfish_sketch.LAYOUT
    "south-screen": [(.09, .91, .12, .28), (.60, .91, .28, .56)],
    "north-screen": [(.09, .91, .12, .28), (.20, .50, .28, .56)],
}


class Tank:
    """One screen's tank as the fish meets it, in the tank's own metres: x along the front from its left end, y up from the inside bottom,
    z toward the room (the front glass, which is the TV's picture, is z = 0; the water is behind it)."""

    def __init__(self, screen, tank=S.TANK):
        self.screen, self.t = screen, tank
        self.W, self.D, self.top = tank["width"], tank["depth"], tank["height"]
        self.front, self.back, self.left, self.right = 0.0, tank["depth"], 0.0, tank["width"]
        self.g0, g1 = S.LAYOUT[screen]["gravel"]
        self.slope = (g1 - self.g0) / tank["depth"]
        self.along = (.14, tank["width"] - .14)
        things = S.build(screen, tank)[0]
        self.stones = [s for s in things if s["shape"] == "ball" and s["r"].min() > .018]
        self.rects = [(a * self.W, b * self.W, c * self.D, d * self.D) for a, b, c, d in OPEN[screen]]

    def ground(self, z):
        return self.g0 + self.slope * (-z - self.front)

    def open(self, p):
        return any(a <= p[0] <= b and c <= -p[1] <= d for a, b, c, d in self.rects)

    def anywhere(self, rng):
        area = np.array([(b - a) * (d - c) for a, b, c, d in self.rects])
        a, b, c, d = self.rects[rng.choice(len(self.rects), p=area / area.sum())]
        return np.array([rng.uniform(a, b), -rng.uniform(c, d)])


class World:
    """Both tanks' ryukins, one in each, as one set of bodies on swim.py. step(): each fish thinks, its reflexes act, its shape is cut into
    pieces, the gravel, the glass, the stones and the surface push on whatever of it meets them, and the water moves it."""

    def __init__(self, seed=1, screens=S.SCREENS, kind=KIND, walls=True):
        self.tanks = [Tank(s) for s in screens]
        n = len(self.tanks)
        self.n, self.walls = n, walls
        self.p = W.Pieces(np.repeat(np.arange(n), PER))
        self.body = Ryukin(self.p, slice(0, n * PER), n, L0, kind)
        rng = np.random.default_rng([seed, 5])
        X, R = [], []
        for tank in self.tanks:
            at = tank.anywhere(rng)
            X.append([at[0], tank.ground(at[1]) + kind["level"] + .02, at[1]])
            a = rng.uniform(0, 2 * np.pi)
            R.append(np.array([[np.cos(a), 0, -np.sin(a)], [0, 1, 0], [np.sin(a), 0, np.cos(a)]]))
        self.swim = W.Swim(self.p, X, R, sink=np.zeros(n), righting=np.full(n, self.body.mass * W.G * kind["metacentre"] * L0))
        self.fins = Fins(self.body, seed)
        self.minds = [Mind(t, seed * 100 + i, kind) for i, t in enumerate(self.tanks)]
        self.who = np.arange(n)
        self.t, self.touch = 0.0, np.zeros(n)
        rad = np.zeros(PER)
        rad[_B:_B + 5] = (self.body.tall + self.body.wide) / 4
        rad[_PV:_PV + 2] = .006
        self.rad = np.tile(rad, n)
        self.solid = np.tile(rad > 0, n)
        self.stiff, self.damp = 40.0, 1.6                      # newtons a metre and per m/s on each piece that meets something

    def ground(self):
        return np.array([t.ground(self.swim.X[i, 2]) for i, t in enumerate(self.tanks)])

    def push(self):
        sw, p = self.swim, self.p
        o = p.owner
        at = sw.X[o] + np.einsum("eij,ej->ei", sw.R[o], p.r)
        v = sw.xi[o, :3] + np.cross(sw.xi[o, 3:], at - sw.X[o])
        f = np.zeros_like(at)

        def wall(past, axis, way):
            on = (past > 0) & self.solid
            f[on, axis] += way * np.maximum(self.stiff * past[on] - self.damp * way * v[on, axis], 0)
            return on
        self.touch[:] = 0
        for i, tank in enumerate(self.tanks):
            m = o == i
            floor = np.where(m, tank.ground(at[:, 2]) - (at[:, 1] - self.rad), -1)
            on = wall(floor, 1, 1.0)
            f[on, 0] -= .5 * v[on, 0]
            f[on, 2] -= .5 * v[on, 2]                                             # the gravel grips a little
            hit = on.any()
            hit |= wall(np.where(m, at[:, 1] + self.rad - tank.top, -1), 1, -1.0).any()
            hit |= wall(np.where(m, at[:, 2] + self.rad + tank.front, -1), 2, -1.0).any()
            hit |= wall(np.where(m, -tank.back - (at[:, 2] - self.rad), -1), 2, 1.0).any()
            hit |= wall(np.where(m, tank.left - (at[:, 0] - self.rad), -1), 0, 1.0).any()
            hit |= wall(np.where(m, at[:, 0] + self.rad - tank.right, -1), 0, -1.0).any()
            rows = np.flatnonzero(m & self.solid)
            for s in tank.stones:
                q = (at[rows] * [1, 1, -1] - s["c"]) @ s["R"]
                size = s["r"] + self.rad[rows, None]
                d = np.linalg.norm(q / size, axis=1)
                inn = d < 1
                if inn.any():
                    out = _unit((q[inn] / size[inn] ** 2) @ s["R"].T) * [1, 1, -1]
                    deep = (1 - d[inn]) * size[inn].min(1)
                    f[rows[inn]] += out * np.maximum(self.stiff * deep - self.damp * np.einsum("ei,ei->e", v[rows[inn]], out), 0)[:, None]
                    hit = True
            self.touch[i] = hit
        return f

    def step(self, dt=DT):
        sw, fins = self.swim, self.fins
        ground = self.ground()
        fins.sense(sw, self.who, ground)
        for i, mind in enumerate(self.minds):
            fins.head[i], fins.u[i], fins.pitch[i], fins.high[i], fins.work[i] = mind.think(dt, sw.X[i], float(fins.yaw[i]), float(fins.speed[i]))
        fins.act(dt)
        sw.step(dt, push=fins.couple(sw, self.who, self.push()))
        self.t += dt

    def pose(self):
        b, f = self.body, self.fins
        return {"X": self.swim.X.copy(), "R": self.swim.R.copy(), "az": b.az.copy(), "el": b.el.copy(), "way": b.way.copy(), "feather": b.feather.copy(),
                "swing": b.swing.copy(), "trail": b.trail.copy(), "open": b.open.copy(), "sail": b.sail.copy(), "wave": b.wave.copy(), "mouth": b.mouth.copy(),
                "do": np.array([("go%d" % m.stage) if m.do == "go" else m.do for m in self.minds]), "touch": self.touch.copy(),
                "speed": f.speed.copy(), "yaw": f.yaw.copy(), "tilt": f.tilt.copy(), "roll": f.roll.copy(), "over": f.over.copy()}


def alone(kind=KIND):
    """One ryukin in open water, no walls, no mind: for the checks."""
    p = W.Pieces(np.zeros(PER, int))
    body = Ryukin(p, slice(0, PER), 1, L0, kind)
    sw = W.Swim(p, [[0, 0, 0]], [np.eye(3)], sink=[0.0], righting=[body.mass * W.G * kind["metacentre"] * L0])
    return p, body, sw, Fins(body)


# ------------------------------------------------------------------------------------------------------------ the track

def where():
    from aquarium.tools.common import workspace
    d = workspace() / "assets" / "goldfish" / "motion"
    d.mkdir(parents=True, exist_ok=True)
    return d


def run(seconds=600.0, seed=1, say=True):
    """Step the world and keep every frame's pose. -> {name: array over frames}."""
    w = World(seed)
    frames, per = [], round(1 / (FPS * DT))
    for i in range(int(seconds * FPS)):
        for _ in range(per):
            w.step()
        frames.append(w.pose())
        if not np.isfinite(w.swim.X).all():
            raise SystemExit(f"the world blew up at {i / FPS:.2f} s")
    track = {k: np.stack([f[k] for f in frames]) for k in frames[0]}
    track["mass"] = np.array(w.body.mass)
    return track


def load():
    with np.load(where() / "track.npz") as f:
        return {k: f[k] for k in f.files}


def runs(flag):
    """[(first, last)] frames of each stretch where flag holds."""
    d = np.diff(np.concatenate([[0], flag.astype(int), [0]]))
    return list(zip(np.flatnonzero(d == 1), np.flatnonzero(d == -1)))


def report(tr):
    """What each fish did, in the film's own measures."""
    n = tr["X"].shape[1]
    T = len(tr["X"]) / FPS
    for i in range(n):
        do = tr["do"][:, i]
        X, yaw = tr["X"][:, i], np.unwrap(tr["yaw"][:, i])
        v = np.linalg.norm(np.diff(X, axis=0), axis=1) * FPS
        print(f"fish {i} ({S.SCREENS[i]}), {T:.0f} s:")
        print("   time: " + ", ".join(f"{k} {np.mean(np.char.startswith(do, k)):.0%}" for k in ("browse", "go", "look", "hang")) + "   (film: browsing 65%)")
        br = [(b - a) / FPS for a, b in runs(do == "browse")]
        drift = [np.linalg.norm(X[b - 1] - X[a]) / L0 for a, b in runs(do == "browse")]
        if br:
            print(f"   browses: {len(br)}, {np.min(br):.1f} to {np.max(br):.1f} s (film 5 to 11); drift over one {np.median(drift):.2f} lengths (film: under 1); "
                  f"nose down {np.degrees(-np.median(tr['tilt'][do == 'browse', i])):.0f} deg (film 20 to 35); middle over gravel {np.median(tr['over'][do == 'browse', i]) * 100:.1f} cm")
        quarter = []
        for a, b in runs(do == "go0"):
            y = np.abs(yaw[a:b + 30] - yaw[a]) if b + 30 <= len(yaw) else np.zeros(1)
            if y.max() > np.pi / 2:
                quarter.append(np.argmax(y > np.pi / 2) / FPS)
        if quarter:
            print(f"   quarter turns on the spot: {len(quarter)}, median {np.median(quarter):.2f} s, {np.min(quarter):.2f} to {np.max(quarter):.2f} (film .5 to .9)")
        q = runs(np.abs(yaw[27:] - yaw[:-27]) > 1.4)
        print(f"   turns of 80 degrees or more inside 0.9 s, anywhere: {len(q)}")
        go = runs(do == "go1")
        if go:
            top = [v[a:b].max() / L0 for a, b in go if b > a + 5]
            far = [np.linalg.norm(X[min(b + 30, len(X) - 1)] - X[a]) / L0 for a, b in go]
            print(f"   pushes: {len(go)}, top speed median {np.median(top):.2f} lengths/s (film 1.3 to 1.5), {np.median(far):.1f} lengths gone (film 1 to 3)")
        roll = np.degrees(tr["roll"][:, i])
        print(f"   roll: within {np.percentile(np.abs(roll), 95):.0f} deg 95% of the time, most {np.abs(roll).max():.0f}; "
              f"near the glass (under 12 cm) {np.mean(-X[:, 2] < .12):.0%}, far (over 20 cm) {np.mean(-X[:, 2] > .20):.0%}; touching something {np.mean(tr['touch'][:, i] > 0):.0%}; "
              f"height {X[:, 1].min() * 100:.0f} to {X[:, 1].max() * 100:.0f} cm")


def best(tr, seconds=20.0, fish=0):
    """The 20 s of the track that show most of what the hero does: a browse, a turn, a push, a look out at the glass, and time further off."""
    do, z = tr["do"][:, fish], -tr["X"][:, fish, 2]
    n = int(seconds * FPS)
    best_, at = -1, 0
    for a in range(0, len(do) - n, FPS // 2):
        d, q = do[a:a + n], z[a:a + n]
        score = (min((d == "browse").mean(), .55) * 2 + min((d == "look").mean(), .2) * 3 + min((q > .20).mean(), .3) * 2 + min((q < .11).mean(), .25) * 2
                 + .3 * (d == "go1").any() + .3 * (d == "go0").any() + .2 * min(len(runs(d == "go1")), 3) - 2.0 * (tr["touch"][a:a + n, fish] > 0).mean())
        if score > best_:
            best_, at = score, a
    return at / FPS


# ------------------------------------------------------------------------------------------------------------ the grey shape

C_BODY, C_CHIN, C_FIN, C_TAIL, C_EYE, C_MOUTH = (.33, .25, .20), (.55, .50, .46), (.62, .50, .40), (.58, .44, .34), (.012, .012, .012), (.03, .015, .012)


def _grid(nu, nv, ring):
    i, j = np.meshgrid(np.arange(nv - 1), np.arange(nu if ring else nu - 1), indexing="ij")
    a, b, c, d = i * nu + j, i * nu + (j + 1) % nu, (i + 1) * nu + j, (i + 1) * nu + (j + 1) % nu
    return np.concatenate([np.stack([a, b, d], -1), np.stack([a, d, c], -1)]).reshape(-1, 3)


class Shape:
    """The grey ryukin: the body as one stiff piece, and each moving part separate. points(pose of one fish) -> (n, 3) in the body's frame."""

    def __init__(self, L=L0):
        self.L = L
        self.body = Ryukin(W.Pieces(np.zeros(PER, int)), slice(0, PER), 1, L)                     # its geometry only
        parts, faces, cols = [], [], []

        def add(P, F, c):
            first = sum(len(p) for p in parts)
            parts.append(np.asarray(P, float))
            faces.append(np.asarray(F) + first)
            cols.append(np.broadcast_to(np.asarray(c, float), (len(P), 3)).copy())
            return slice(first, first + len(P))
        # the body
        ns, nu = 46, 30
        s = (1 - np.cos(np.linspace(0, np.pi, ns))) / 2
        u = np.linspace(0, 2 * np.pi, nu, endpoint=False)
        mid, half = (top(s) + bot(s)) / 2, (top(s) - bot(s)) / 2
        pear = 1 - .24 * np.sin(u)[None] * np.clip((s - .2) / .25, 0, 1)[:, None]                  # a pear from behind: narrow at the hump, full at the belly
        P = np.stack([wid(s)[:, None] * np.cos(u)[None] * pear, mid[:, None] + half[:, None] * np.sin(u)[None], np.broadcast_to((s - .5)[:, None], (ns, nu))], -1).reshape(-1, 3) * L
        c = np.tile(np.array(C_BODY), (len(P), 1))
        chin = ((P[:, 2] / L + .5) < .30) & (P[:, 1] / L < -.10)
        c[chin] = C_CHIN
        self.i_body = add(P, _grid(nu, ns, True), c)
        self.rear = np.flatnonzero(P[:, 2] > (STALK - .5) * L)
        # the eyes
        for sg in (-1, 1):
            v, uu = np.meshgrid(np.linspace(0, np.pi, 7), np.linspace(0, 2 * np.pi, 10, endpoint=False), indexing="ij")
            E = np.stack([np.sin(v) * np.cos(uu), np.sin(v) * np.sin(uu), np.cos(v)], -1).reshape(-1, 3) * .046 + [sg * .172, -.062, .205 - .5]
            add(E * L, _grid(10, 7, True), C_EYE)
        # the top fin: a strip of rays, leaning back
        xd = np.linspace(0, 1, 15)
        sd = DORSAL_AT + DORSAL_LONG * xd
        hd = DORSAL_HIGH * np.clip(xd / .06, 0, 1) ** .5 * (1 - .72 * xd ** 2.4)              # a stiff front edge, tall, falling away aft in a curve
        low = np.stack([0 * sd, top(sd) - .03, sd - .5], 1)
        high = np.stack([0 * sd, top(sd) + hd, sd - .5 + .20 * (1 - .75 * xd)], 1)
        rows = np.linspace(0, 1, 6)[:, None, None]
        self.i_sail = add(((1 - rows) * low + rows * high).reshape(-1, 3) * L, _grid(len(sd), 6, False), C_FIN)
        self.sail_up, self.sail_at = np.repeat(rows[:, 0, 0], len(sd)), np.tile(xd, 6)
        # the belly fins and the small fins under the tail: fixed
        for sg in (-1.0, 1.0):
            for at, a, ln, wd in (((sg * PELVIC_AT[0], PELVIC_AT[1], PELVIC_AT[2] - .5), PELVIC_WAY(sg), PELVIC_LEN, PELVIC_WIDE),
                                  ((sg * .05, bot(.90) + .05, .90 - .5), (sg * .15, -.62, .77), .23, .19)):
                a = _unit(np.array(a))
                x = np.cross(_unit(np.cross(a, [0, 0, 1.0])), a)
                rho, v = np.meshgrid(np.linspace(0, 1, 4), np.linspace(-1, 1, 5), indexing="ij")
                Q = np.array(at) + (rho * ln * (1 - .15 * v ** 2))[..., None] * a + (rho ** .8 * v * wd / 2)[..., None] * x
                add(Q.reshape(-1, 3) * L, _grid(5, 4, False), C_FIN)
        self.rest = np.concatenate(parts)
        nrest = len(self.rest)
        # the moving parts: places filled by points()
        self.rho_t, self.x_t = np.meshgrid(np.linspace(0, 1, 7), np.linspace(-1, 1, 21), indexing="ij")
        self.i_tail = [add(np.zeros((self.rho_t.size, 3)), _grid(21, 7, False), C_TAIL) for _ in range(2)]
        self.rho_p, self.x_p = np.meshgrid(np.linspace(0, 1, 5), np.linspace(-1, 1, 7), indexing="ij")
        self.i_pec = [add(np.zeros((self.rho_p.size, 3)), _grid(7, 5, False), C_FIN) for _ in range(2)]
        self.ring = np.linspace(0, 2 * np.pi, 12, endpoint=False)
        F = np.concatenate([[[12 * j + k, 12 * j + (k + 1) % 12, 12 * (j + 1) + (k + 1) % 12], [12 * j + k, 12 * (j + 1) + (k + 1) % 12, 12 * (j + 1) + k]] for j in range(2) for k in range(12)]
                           + [np.array([[24 + k, 24 + (k + 1) % 12, 36] for k in range(12)])])
        cm = np.concatenate([np.tile(C_CHIN, (24, 1)), np.tile(C_MOUTH, (13, 1))])
        self.i_mouth = add(np.zeros((37, 3)), F, cm)
        self.faces, self.colours = np.concatenate(faces), np.concatenate(cols)
        self.n = len(self.colours)
        self.fixed = nrest

    def points(self, pose):
        """pose: {"az": (2,), "el", "way", "feather", "swing", "trail", "open", "mouth"} of one fish."""
        b, L = self.body, self.L
        b.az, b.el, b.way, b.feather = (np.asarray(pose[k], float)[None] for k in ("az", "el", "way", "feather"))
        b.swing, b.trail, b.open = (np.atleast_1d(np.asarray(pose[k], float)) for k in ("swing", "trail", "open"))
        P = np.zeros((self.n, 3))
        P[:self.fixed] = self.rest
        rear = self.rear                                       # the stalk: the very end of the body goes round with the swing, about its own upright axis
        Q = self.rest[rear]
        back = Q[:, 2] - (STALK - .5) * L
        g = float(b.swing[0] + b.k["root"] * b.trail[0]) * np.clip(back / ((1 - STALK) * L), 0, 1) ** 1.5
        P[rear] = np.stack([Q[:, 0] * np.cos(g) + .5 * back * np.sin(g), Q[:, 1], Q[:, 2] - Q[:, 0] * np.sin(g) * .6], 1)
        i = self.i_sail                                        # the top fin bends over to a side, more toward its rear, with a slow ripple down it
        lean, wave, h = float(pose["sail"]), 2 * np.pi * float(pose["wave"]), self.sail_up
        P[i, 0] += DORSAL_HIGH * L * h ** 1.6 * (np.sin(lean) * (.45 + .55 * self.sail_at) + .10 * np.sin(wave - 4.5 * self.sail_at) * (.3 + self.sail_at))
        P[i, 1] -= DORSAL_HIGH * L * h ** 2 * (1 - np.cos(lean))
        rr = self.rho_t * TAIL_LEN * L * (.70 + .30 * np.abs(self.x_t) ** 1.3) * (1 - .20 * np.abs(self.x_t) ** 8)        # a fork, each lobe's end round
        for side, sg in ((0, -1.0), (1, 1.0)):
            ripple = .030 * L * (rr.ravel() / (TAIL_LEN * L)) ** 2 * np.sin(wave - 3.2 * self.x_t.ravel() + sg)
            P[self.i_tail[side]] = b.fan(rr.ravel(), self.x_t.ravel(), sg)[0] + np.array([ripple, 0 * ripple, 0 * ripple]).T
        hinge, a, nrm, across = b.pec()
        for side in (0, 1):
            Q = hinge[0, side] + (self.rho_p * PEC_LEN * L * (1 - .18 * self.x_p ** 2))[..., None] * a[0, side] + (self.rho_p ** .8 * self.x_p * PEC_WIDE * L / 2)[..., None] * across[0, side]
            P[self.i_pec[side]] = Q.reshape(-1, 3)
        m = float(pose["mouth"])
        ring = lambda wide, high, up, z: np.stack([wide * np.cos(self.ring), up + high * np.sin(self.ring), np.full(12, z)], 1)
        P[self.i_mouth] = np.concatenate([ring(.085, .075, -.035, -.5 + .035), ring(.040 + .022 * m, .026 + .036 * m, -.045, -.5 - .010 - .040 * m),
                                          ring(.022 + .030 * m, .006 + .042 * m, -.045, -.5 - .006 - .036 * m), [[0, -.045, -.5 + .015]]]) * L
        return P


def fish_pose(tr, f, i):
    return {k: tr[k][f, i] for k in ("az", "el", "way", "feather", "swing", "trail", "open", "mouth", "sail", "wave")}


# ------------------------------------------------------------------------------------------------------------ drawing

def _hull(p):
    p = sorted(set(map(tuple, np.round(p, 1))))
    if len(p) < 3:
        return p
    cr = lambda o, a, b: (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
    lo, hi = [], []
    for q in p:
        while len(lo) >= 2 and cr(lo[-2], lo[-1], q) <= 0:
            lo.pop()
        lo.append(q)
    for q in reversed(p):
        while len(hi) >= 2 and cr(hi[-2], hi[-1], q) <= 0:
            hi.pop()
        hi.append(q)
    return lo[:-1] + hi[:-1]


class View:
    """One picture: a pane, what is behind it (`back`, `veil`: linear light; `q`: one over how far behind the eye's plane the background is, to
    hide what goes behind it; `floor`: where the gravel shows), and how a place in a tank becomes a place in the picture's own space."""

    def __init__(self, pane, size, back, q, floor, place, veil=None, loss=.0):
        from aquarium.tools import scene_film as F
        self.F, self.pane, self.size, self.back, self.q, self.floor, self.place = F, pane, size, back, q, floor, place
        self.veil = np.ascontiguousarray(np.broadcast_to(np.asarray([.10, .16, .20]) if veil is None else veil, back.shape), np.float64)
        self.water = F.Water(np.ones(3), np.array([.2, .2, .2]), np.full(3, loss))

    def project(self, P, ss=1):
        eye, ll, right, up, toward, width, height, glass = self.F.frame(self.pane)
        rel = eye - P
        k = rel @ toward
        hit = eye - rel * (glass / np.maximum(k, 1e-3))[:, None] - ll
        return np.stack([hit @ right / width * self.size[0] * ss, (1 - hit @ up / height) * self.size[1] * ss], 1)

    def draw(self, bodies, shadows, t):
        """bodies: [(skin, points in the picture's space, axes)]; shadows: [(points on the gravel, how high the thing is over it)]."""
        from PIL import Image, ImageDraw, ImageFilter
        F = self.F
        w, h = self.size[0] * F.SS, self.size[1] * F.SS
        eye, ll, right, up, toward, width, height, glass = F.frame(self.pane)
        back = self.back
        if shadows:
            dark = np.zeros(self.size[::-1])
            ring = [(0.0, 0.0)] + [(np.cos(a), np.sin(a)) for a in np.arange(6) * np.pi / 3] + [(.5 * np.cos(a), .5 * np.sin(a)) for a in (np.arange(6) + .5) * np.pi / 3]
            for P, high in shadows:
                acc = np.zeros(self.size[::-1])
                for ox, oz in ring:                            # from each part of the lamp, the shadow falls a little aside
                    m = Image.new("L", self.size, 0)
                    poly = _hull(self.project(P + np.array([ox, 0.0, oz]) * .30 * high))
                    if len(poly) >= 3:
                        ImageDraw.Draw(m).polygon(poly, fill=255)
                        acc += np.asarray(m, float)
                acc = np.asarray(Image.fromarray((acc / len(ring)).astype(np.uint8)).filter(ImageFilter.GaussianBlur(.8)), float) / 255
                dark = np.maximum(dark, acc * np.clip(1.15 - high / .16, .35, 1))
            back = back * (1 - .66 * dark * self.floor)[..., None]
        out, zb, ids, bary = np.empty((h, w, 3)), np.zeros((h, w)), np.full((h, w), -1), np.empty((h, w, 2))
        first, rows = 0, []
        for skin, P, axes in bodies:
            P = np.ascontiguousarray(P, np.float64)
            m = skin.mesh
            a = (np.ascontiguousarray(m["faces"], np.int64), np.ascontiguousarray(m["colours"], np.float64), np.ascontiguousarray(m["flat"], np.float64),
                 np.ascontiguousarray(m["skin"], np.int64), skin.maps, skin.relief, skin.across)
            rel = eye - P
            k = rel @ toward
            hit = eye - rel * (glass / np.maximum(k, 1e-3))[:, None] - ll
            scr = np.stack([hit @ right / width * w, (1 - hit @ up / height) * h], 1)
            F.cover(scr, k, a[0], first, zb, ids, bary)
            rows.append((first, skin, P, np.ascontiguousarray(axes, np.float64), a))
            first += len(a[0])
        if self.q is not None:                                 # what stands in front of the animal hides it
            behind = zb < np.repeat(np.repeat(self.q, F.SS, 0), F.SS, 1)
            zb[behind], ids[behind] = 0, -1
        for first, skin, P, axes, (Fc, C, flat, which, maps, relief, across) in rows:
            F.shade(out, first, ids, bary, P, F.normals(P, Fc), Fc, C, flat, which, maps, relief, across, axes, float(skin.half), float(skin.length), eye, float(t),
                    self.water.light, self.water.water)
        return F.finish(out, zb, np.ascontiguousarray(back, np.float64), self.veil, glass, self.water.loss, F.CURVE, F.NOISE, F.SS, int(t * 7919 * FPS))


def pebbles(img, at, floor, size=.0055):
    """Grains on the grey gravel, so that a fish's place over it can be read: `at` in the tank's metres, a cell a grain, fading into an even grey with
    distance where a grain is smaller than a point of the picture."""
    gx, gz = at[..., 0] / size, (at[..., 2] + at[..., 1]) / size
    i, j = np.floor(gx), np.floor(gz)
    rnd = lambda a, b, k: (np.sin(a * 127.1 + b * 311.7 + k * 74.7) * 43758.5453) % 1
    near, tone, edge = np.full(gx.shape, 9.0), np.zeros(gx.shape), np.full(gx.shape, 9.0)
    for di in (-1, 0, 1):
        for dj in (-1, 0, 1):
            a, b = i + di, j + dj
            d = np.hypot(a + .15 + .7 * rnd(a, b, 0) - gx, b + .15 + .7 * rnd(a, b, 1) - gz)
            hit = d < near
            edge = np.where(hit, near, np.minimum(edge, d))
            tone, near = np.where(hit, rnd(a, b, 2), tone), np.where(hit, d, near)
    grain = (.80 + .32 * tone) * (.62 + .38 * np.clip((edge - near) / .35, 0, 1))
    step = np.hypot(np.gradient(gx, axis=1), np.gradient(gz, axis=1)) + np.hypot(np.gradient(gx, axis=0), np.gradient(gz, axis=0))
    keep = np.clip(1.6 - step, 0, 1)
    return img * np.where(floor, grain * keep + .87 * (1 - keep), 1.0)[..., None]


def tv_view(screen, size=(960, 540), crop=None):
    """A real TV at life size onto its tank: the sketch's grey layout behind, the water squashed toward the glass by 1/K as the sketch has it.
    `crop` (right, up, wide): a piece of that same picture enlarged (goldfish_sketch.look)."""
    from aquarium.tools import scene_film as F
    pane = S.panes()[screen]                                   # aquarium/service/panes.py's window, the eye's numbers from the sketch tool's top
    import hashlib
    tag = "" if crop is None else "-%.3f-%.3f-%.3f" % tuple(crop)
    key = Path.home() / ".cache" / "sm-aquarium-film" / f"goldfish-back-{screen}-{size[0]}{tag}-{hashlib.sha1(Path(S.__file__).read_bytes()).hexdigest()[:10]}.npz"
    if not key.exists():
        key.parent.mkdir(parents=True, exist_ok=True)
        img, _, more = S.look(screen, pane, S.TANK, size[0], with_fish=False, full=True, crop=crop)
        np.savez(key, img=img, t=more["t"], kind=more["kind"], at=more["at"].astype(np.float32))
    with np.load(key) as f:
        img, t, kind, at = f["img"], f["t"], f["kind"], f["at"].astype(float)
    glass, origin = F.frame(pane)[7], pane["ll"].copy()
    if crop is not None:                                       # the same eye, a smaller window
        right, up = (pane["lr"] - pane["ll"]) / pane["width"], (pane["ul"] - pane["ll"]) / pane["height"]
        w, h = crop[2], crop[2] * pane["height"] / pane["width"]
        ll = pane["mid"] + right * (crop[0] - w / 2) + up * (crop[1] - h / 2)
        pane = {**pane, "ll": ll, "lr": ll + right * w, "ul": ll + up * h}
    floor = kind == S.KINDS.index("floor")
    place = lambda P: origin + P * [1, 1, 1 / S.K]
    return View(pane, size, pebbles(img.astype(float), at, floor) ** 2.2, 1 / (glass * (1 + t)), floor, place, veil=np.array(S.WATER_TINT) ** 2.2 * .8,
                loss=S.FOG * S.K)


def close_view(tank: Tank, look_at, toward, size=(480, 270), across=.56, back=.55, up=.10):
    """A camera of our own inside the tank, as the film's is: `back` metres from `look_at` along `toward` (level), `up` above it, the picture
    `across` metres wide where the fish is. The gravel is drawn plain with a grain, the far glass plain: only for reading the motion."""
    toward = _unit(np.array([toward[0], 0.0, toward[2]]))
    eye = look_at + toward * back + [0, up, 0]
    out = _unit(eye - look_at)
    right = _unit(np.cross([0, 1.0, 0], out))
    upv = np.cross(out, right)
    d = .25
    wide, high = across * d / back, across * d / back * size[1] / size[0]
    mid = eye - out * d
    pane = {"eye": eye, "ll": mid - right * wide / 2 - upv * high / 2, "lr": mid + right * wide / 2 - upv * high / 2, "ul": mid - right * wide / 2 + upv * high / 2}
    u, v = np.meshgrid((np.arange(size[0]) + .5) / size[0], 1 - (np.arange(size[1]) + .5) / size[1])
    ray = pane["ll"] + u[..., None] * right * wide + v[..., None] * upv * high - eye
    # the gravel: y = g0 + slope (-z - front)
    den = ray[..., 1] + tank.slope * ray[..., 2]
    tf = (tank.g0 + tank.slope * (-eye[2] - tank.front) - eye[1]) / np.where(np.abs(den) < 1e-9, 1e-9, den)
    floor = (tf > 0) & (den < 0)
    hit = eye + tf[..., None] * ray
    fade = np.exp(-np.clip(tf, 0, 50) * np.linalg.norm(ray, axis=-1) * .5)
    img = np.where(floor, .60 * (.45 + .55 * fade), .16 + .10 * v)
    img = pebbles(np.repeat(img[..., None], 3, 2), np.where(floor[..., None], hit * [1, 0, 1], 0.0), floor)
    q = np.where(floor, 1 / np.maximum((eye - hit) @ out, 1e-3), 0.0)
    return View(pane, size, img ** 2.2, q, floor, lambda P: P, veil=np.array([.05, .06, .07]), loss=.5)


def fish_things(shape: Shape, skin, view: View, tank: Tank, X, R, pose):
    """One fish for View.draw: its body, and its shadow straight down on the gravel (the lamp is overhead)."""
    P = shape.points(pose) @ R.T + X
    down = P.copy()
    down[:, 1] = tank.ground(P[:, 2])
    high = float(X[1] - tank.ground(X[2]))
    body = shape.i_body
    sh = [(view.place(down[body]), high)] + [(view.place(down[s]), high) for s in shape.i_tail]
    return (skin, view.place(P), R), sh


def both(tr, f, shape, skin, views, tanks):
    """Both TVs side by side, the left TV on the left, at frame f of the track."""
    pics = []
    for i, (view, tank) in enumerate(zip(views, tanks)):
        thing, sh = fish_things(shape, skin, view, tank, tr["X"][f, i], tr["R"][f, i], fish_pose(tr, f, i))
        pics.append(view.draw([thing], sh, f / FPS))
    return np.concatenate(pics, 1)


def _setup(size=(960, 540)):
    from aquarium.tools import scene_film as F
    shape = Shape()
    skin = F.Plain(shape.rest if False else np.zeros((shape.n, 3)), shape.faces, shape.colours)
    return shape, skin, [tv_view(s, size) for s in S.SCREENS], [Tank(s) for s in S.SCREENS]


def on_glass(tr, fish):
    """Where each frame's fish is seen on its TV: (frames, 2) metres right and up of the pane's middle."""
    pane = S.panes()[S.SCREENS[fish]]
    e = pane["eye"] - pane["mid"]
    p = tr["X"][:, fish] * [1, 1, 1 / S.K] - [S.TANK["width"] / 2, S.TANK["height"] / 2, 0]
    return (e + (p - e) * (e[2] / (e[2] - p[:, 2]))[:, None])[:, :2]


def piece(tr, seconds=20.0, fish=0, wide=.62):
    """The stretch that shows most of the fish's day while it stays inside one fixed piece of its TV `wide` metres across: (first second, crop)."""
    g, do, z = on_glass(tr, fish), tr["do"][:, fish], -tr["X"][:, fish, 2]
    n, tall = int(seconds * FPS), wide * S.TANK["height"] / S.TANK["width"]
    top_, found = -9.0, None
    for a in range(FPS, len(do) - n, FPS // 2):
        q = g[a:a + n]
        lo, hi = q.min(0), q.max(0)
        out = max(hi[0] - lo[0] + .20 - wide, 0) + max(hi[1] - lo[1] + .17 - tall, 0)
        d, zz = do[a:a + n], z[a:a + n]
        score = (-20 * out + min((d == "browse").mean(), .6) + .5 * min(len(runs(d == "go1")), 3) + 1.2 * min((d == "look").mean() * 4, 1) + 2.5 * min(np.ptp(zz), .18) / .18
                 + 1.5 * min((np.abs(tr["R"][a:a + n, fish, 0, 2]) > .75).mean(), .6) - 1.5 * max((tr["R"][a:a + n, fish, 2, 2] > .75).mean() - .2, 0)
                 - 2.0 * (tr["touch"][a:a + n, fish] > 0).mean())
        if score > top_:
            top_, found = score, (a / FPS, (float((lo + hi)[0] / 2), float(max((lo + hi)[1] / 2 + .02, -S.TANK["height"] / 2 + tall / 2)), wide))
    return found


def one_film(path, tr, fish, t0, seconds, crop=None, size=(1280, 720), fps=30):
    """One TV, whole or a piece of it, as a film."""
    from aquarium.tools import scene_film as F
    shape, tank, view = Shape(), Tank(S.SCREENS[fish]), tv_view(S.SCREENS[fish], size, crop)
    skin = F.Plain(np.zeros((shape.n, 3)), shape.faces, shape.colours)
    film = F.Film(path, size, fps)
    for t in np.arange(t0, t0 + seconds - 1e-6, 1 / fps):
        f = round(t * FPS)
        thing, sh = fish_things(shape, skin, view, tank, tr["X"][f, fish], tr["R"][f, fish], fish_pose(tr, f, fish))
        film.add(view.draw([thing], sh, f / FPS))
    film.close()


def chatter(seconds=40.0, seed=1):
    """The share of steps in which each control, and the turning rates, change direction: a reflex that answers itself every step would be near 50 %."""
    w, log = World(seed), []
    for _ in range(int(seconds / DT)):
        w.step()
        b = w.body
        log.append(np.concatenate([b.az.ravel(), b.el.ravel(), b.feather.ravel(), b.swing, b.trail, b.open, b.lean, w.fins.gas, w.swim.xi[:, 3:].ravel()]))
    d = np.diff(np.array(log), axis=0)
    flips = ((d[1:] * d[:-1]) < 0).mean(0)
    names = [f"{k}{i}" for k, m in (("sweep", 4), ("lift", 4), ("feather", 4), ("swing", 2), ("trail", 2), ("open", 2), ("lean", 2), ("gas", 2), ("turning", 6)) for i in range(m)]
    print("changes of direction, share of steps:", ", ".join(f"{k} {v:.1%}" for k, v in zip(names, flips)))
    print("worst:", names[int(np.argmax(flips))], f"{flips.max():.1%} (over 10 to 20 % is chatter)")


def _label(pic, text, size=15):
    from PIL import Image, ImageDraw
    im = Image.fromarray(pic)
    ImageDraw.Draw(im).text((6, 4), text, fill=(255, 226, 150), font=S._font(size))
    return np.asarray(im)


def close_frames(tr, fish, frames, look_frame, side, size=(480, 270), across=.56, tank=None, shape=None, skin=None, toward=None):
    """Close pictures of one fish at `frames`, from one fixed camera placed as the film's is at `look_frame`: `side` = 1: from the fish's right,
    -1: its left, 0: from in front of it (it faces the camera). Or `toward`: the way from the fish to the camera."""
    from aquarium.tools import scene_film as F
    tank = tank or Tank(S.SCREENS[fish])
    shape = shape or Shape()
    skin = skin or F.Plain(np.zeros((shape.n, 3)), shape.faces, shape.colours)
    R, X = tr["R"][look_frame, fish], tr["X"][look_frame, fish].copy()
    if toward is None:
        toward = R[:, 0] * side if side else -R[:, 2]
    view = close_view(tank, X, toward, size, across)
    out = []
    for f in frames:
        thing, sh = fish_things(shape, skin, view, tank, tr["X"][f, fish], tr["R"][f, fish], fish_pose(tr, f, fish))
        out.append(view.draw([thing], sh, f / FPS))
    return out


def shape_sheet(path, size=(480, 360)):
    """The grey shape at rest from six sides, to judge its outline beside the photographs."""
    from aquarium.tools import scene_film as F
    shape, tank = Shape(), Tank(S.SCREENS[0])
    skin = F.Plain(np.zeros((shape.n, 3)), shape.faces, shape.colours)
    X = np.array([tank.rects[0][0] + .30, tank.ground(-.10) + .085, -.10])
    pose = {"az": np.full(2, PEC_REST[0]), "el": np.full(2, PEC_REST[1]), "way": np.zeros(2), "feather": np.full(2, np.pi / 4), "swing": 0.0, "trail": 0.0,
            "open": KIND["open_idle"], "mouth": .3, "sail": .12, "wave": 0.0}
    pics = []
    for text, toward, up, kw in (("side", (1, 0, 0), .03, {}), ("from behind and to the side", (.7, 0, .7), .10, {}), ("from behind", (0, 0, 1), .06, {}),
                                 ("head on", (0, 0, -1), .04, {}), ("from above", (.05, 0, 1), .60, {"back": .12}), ("tail swung 40 degrees, fan open", (.5, 0, .85), .16, {"swing": .7, "open": 1.0, "trail": -.3})):
        back = kw.get("back", .55)
        view = close_view(tank, X, np.array(toward, float), size, across=.30 * back / float(np.hypot(back, up)), back=back, up=up)
        thing, sh = fish_things(shape, skin, view, tank, X, np.eye(3), {**pose, **{k: v for k, v in kw.items() if k != "back"}})
        pics.append(_label(view.draw([thing], sh, 0.0), text, 14))
    F.save(sheet(pics, 3), path)


def find_moments(tr, fish=0):
    """The film's three telling moments in our own track, wherever they happened: (a) a turn of about a quarter on the spot that ends in a
    browse; (b) the end of a browse, turning away and going; (c) facing out at the glass. Each (first frame, last frame), or None."""
    do, yaw, X = tr["do"][:, fish], np.unwrap(tr["yaw"][:, fish]), tr["X"][:, fish]
    go_ = np.char.startswith(do, "go")
    a, b, c, best_a, best_b = None, None, None, -9.0, -9.0
    last = len(do) - 1
    w, after = round(.9 * FPS), round(3.4 * FPS)
    for f in range(FPS, last - w - after - 8, 2):             # (a): about a quarter turn inside .9 s, wherever it came from, and then browsing there
        turned = abs(yaw[f + w + 20] - yaw[f])
        if turned < 1.25 or not (do[f + w + 6:f + w + 6 + after] == "browse").all():
            continue
        moved = np.linalg.norm(X[f + w + after] - X[f]) / L0
        score = -abs(turned - 1.6) - .5 * moved - 3 * tr["touch"][f:f + w + after, fish].mean() - .5 * (do[f:f + w] == "go1").mean()
        if score > best_a:
            a, best_a = (f, f + w), score
    for s, e in runs(do == "browse"):
        e2 = e
        while e2 < last and go_[e2]:
            e2 += 1
        if e2 > e + 20 and e > 2 * FPS and e + 45 < last:
            turned, moved = abs(yaw[min(e + 30, last)] - yaw[e]), np.linalg.norm(X[min(e + 45, last)] - X[e]) / L0
            score = -abs(turned - 1.9) + min(moved, 1.5) - 3 * tr["touch"][e:e + 45, fish].mean()
            if score > best_b:
                b, best_b = (e, e2), score
    for s, e in runs(do == "look"):
        if e - s > 2 * FPS and abs(wrap(tr["yaw"][s + FPS, fish] - np.pi)) < .35:
            c = (s + FPS, e)
            break
    return a, b, c


# the film's twelve frames: seconds from the first of each group (aquarium/handover/goldfish.md)
FILM = [("5:01.6 tail-on, starting to turn", 0, 0.0), ("5:01.9 pivots on the spot", 0, .3), ("5:02.2 side-on, nose going down", 0, .6), ("5:03.0 browsing: nose-down", 0, 1.4),
        ("5:04.0 lips at the grains", 0, 2.4), ("5:05.0 two seconds on: same place", 0, 3.4), ("5:13.0 lifts and turns away", 1, 0.0), ("5:13.4 the tail fan swings round", 1, .4),
        ("5:13.8 tail-on, waddling off", 1, .8), ("5:14.4 1 s later", 1, 1.4), ("5:48.0 face-on, mouth", 2, 0.0), ("5:48.2 0.2 s later", 2, .2)]


def twelve(tr, fish=0, size=(480, 270)):
    """Our twelve frames at the film's spacing, from cameras placed as the film's was. -> (pictures, what was found)."""
    from aquarium.tools import scene_film as F
    a, b, c = find_moments(tr, fish)
    shape, tank = Shape(), Tank(S.SCREENS[fish])
    skin = F.Plain(np.zeros((shape.n, 3)), shape.faces, shape.colours)
    pics, said = [], []
    groups = {0: a, 1: b, 2: c}
    start = {}
    last = len(tr["X"]) - 1
    if a:                                                     # the film's camera is behind the fish as the turn begins: ours too
        go, s = a
        yaw = np.unwrap(tr["yaw"][:, fish])
        t0 = go + int(np.argmax(np.abs(yaw[go:s + 1] - yaw[go]) > .15))            # the turn is under way
        across_ = tr["R"][min(s + 45, last), fish][:, 0]                         # and square to it once it has turned: its side, the one its tail was toward
        start[0] = (t0, dict(look_frame=min(s + 30, last), side=1, toward=across_ * np.sign(across_ @ tr["R"][t0, fish][:, 2])))
    if b:                                                     # and behind it as it goes off
        e, e2 = b
        start[1] = (e - 3, dict(look_frame=e - 3, side=1, toward=tr["R"][min(e + 27, last), fish][:, 2]))
    if c:
        start[2] = (c[0], dict(look_frame=c[0], side=0, across=.40))
    for text, g, dt in FILM:
        if g not in start:
            pics.append(np.zeros((size[1], size[0], 3), np.uint8))
            continue
        f0, kw = start[g]
        f = min(f0 + round(dt * FPS), len(tr["X"]) - 1)
        pic = close_frames(tr, fish, [f], size=size, tank=tank, shape=shape, skin=skin, **{"across": .46, **kw})[0]
        pics.append(_label(pic, f"ours {f / FPS:.1f} s  (film {text})", 13))
    said = {k: (None if v is None else [int(x) for x in v]) for k, v in groups.items()}
    return pics, said


FILM_AT = [301.6, 301.9, 302.2, 303.0, 304.0, 305.0, 313.0, 313.4, 313.8, 314.4, 348.0, 348.2]       # seconds into the film, as FILM


def film_frames(size=(480, 270), times=FILM_AT, labels=True):
    """The film's own frames at `times`, cut once and kept in the workspace (never in the repo)."""
    import subprocess
    from PIL import Image
    src = where().parent / "references" / "film" / "ryukin_on_gravel_9TdfY9ys5a0.mp4"
    keep = where() / "film"
    keep.mkdir(exist_ok=True)
    out = []
    for k, t in enumerate(times):
        f = keep / f"at_{t:07.2f}_{size[0]}.jpg"
        if not f.exists():
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-threads", "1", "-ss", f"{t:.3f}", "-i", str(src), "-frames:v", "1", "-vf", f"scale={size[0]}:{size[1]}", "-q:v", "3", str(f)], check=True)
        pic = np.asarray(Image.open(f).convert("RGB"))
        out.append(_label(pic, "film " + (FILM[k][0] if labels and times is FILM_AT else f"{int(t // 60)}:{t % 60:04.1f}"), 13))
    return out


def compare(tr, path, fish=0):
    """The judging sheet: the film's twelve frames above, ours below at the same spacing in time."""
    from aquarium.tools import scene_film as F
    ours, said = twelve(tr, fish)
    top_, low = sheet(film_frames(), 4), sheet(ours, 4)
    bar = np.full((10, top_.shape[1], 3), 90, np.uint8)
    F.save(np.concatenate([top_, bar, low]), path)
    return said


def sheet(pics, cols, gap=4):
    h, w = pics[0].shape[:2]
    rows = -(-len(pics) // cols)
    out = np.full((rows * h + (rows - 1) * gap, cols * w + (cols - 1) * gap, 3), 16, np.uint8)
    for k, p in enumerate(pics):
        y, x = (k // cols) * (h + gap), (k % cols) * (w + gap)
        out[y:y + h, x:x + w] = p
    return out


# ------------------------------------------------------------------------------------------------------------ the checks and the commands

def prims():
    """From rest in open water, hold one wish for 2 s and say what the fish did: the check that each stroke does what the reflexes take it to."""
    print(f"body {L0 * 100:.1f} cm, mass {alone()[1].mass * 1000:.0f} g")
    rows = [("nothing wanted (fins flutter)", dict()), ("go 0.15 m/s", dict(u=.15)), ("back off 0.05 m/s", dict(u=-.05)), ("turn right 90", dict(head=np.pi / 2)),
            ("turn left 90", dict(head=-np.pi / 2)), ("nose down 30", dict(pitch=-.52)), ("rise 5 cm", dict(high=.05)), ("go, then stop at 1.0 s", dict(u=.15, stop=1.0))]
    for name, want in rows:
        p, body, sw, fins = alone()
        fins.high[:] = 0.0
        log = []
        for i in range(int(4.0 / DT)):
            fins.sense(sw, np.arange(1), np.zeros(1))
            fins.head[:] = want.get("head", np.nan)
            fins.u[:] = want.get("u", 0.0) if i * DT < want.get("stop", 9) else 0.0
            fins.pitch[:], fins.high[:] = want.get("pitch", 0.0), want.get("high", 0.0)
            fins.act(DT)
            sw.step(DT, push=fins.couple(sw, np.arange(1), np.zeros((PER, 3))))
            log.append((i * DT, float(fins.speed[0]), float(fins.yaw[0]), float(fins.tilt[0]), float(fins.roll[0]), *sw.X[0]))
        g = np.array(log)
        yaw = np.degrees(np.unwrap(g[:, 2]))
        q = np.argmax(np.abs(yaw) > 80) * DT if np.abs(yaw).max() > 80 else np.nan
        at = lambda t: g[int(t / DT) - 1]
        print(f"{name:32s} speed at .5/1/2 s {at(.5)[1] / L0:+.2f} {at(1)[1] / L0:+.2f} {at(2)[1] / L0:+.2f} lengths/s; gone {np.linalg.norm(at(2)[5:8] * [1, 0, 1]) / L0:.2f} lengths; "
              f"yaw {yaw[int(1 / DT)]:+.0f} at 1 s, {yaw[-1]:+.0f} at the end (80 deg at {q:.2f} s); tilt {np.degrees(at(1)[3]):+.0f} {np.degrees(at(2)[3]):+.0f} {np.degrees(at(4)[3]):+.0f} at 1/2/4 s; roll most {np.degrees(np.abs(g[:, 4]).max()):.0f}; "
              f"height {at(2)[6] * 100:+.1f} cm")


def main(argv):
    from aquarium.tools import scene_film as F
    cmd = argv[0] if argv else ""
    if cmd == "prims":
        return prims()
    if cmd == "shape":
        return shape_sheet(argv[1])
    if cmd == "chatter":
        return chatter()
    if cmd == "count":
        tr = run(float(argv[1]) if len(argv) > 1 else 600.0, int(argv[2]) if len(argv) > 2 else 1)
        np.savez(where() / "track.npz", **tr)
        report(tr)
        print("moments (frames):", find_moments(tr), " best 20 s from", best(tr))
        return
    tr = load()
    if cmd == "still":
        shape, skin, views, tanks = _setup((int(argv[3]), int(argv[3]) * 9 // 16) if len(argv) > 3 else (960, 540))
        F.save(both(tr, round(float(argv[2]) * FPS), shape, skin, views, tanks), argv[1])
    elif cmd == "clip":                                        # OUT [T0|best] [SECONDS] [PIXELS across a TV] [FPS]
        t0 = float(argv[2]) if len(argv) > 2 and argv[2] != "best" else best(tr)
        seconds = float(argv[3]) if len(argv) > 3 else 20.0
        wide, fps = (int(argv[4]) if len(argv) > 4 else 960), (int(argv[5]) if len(argv) > 5 else FPS)
        shape, skin, views, tanks = _setup((wide, wide * 9 // 16))
        film = F.Film(argv[1], (2 * wide, wide * 9 // 16), fps)
        for t in np.arange(t0, t0 + seconds - 1e-6, 1 / fps):
            film.add(both(tr, round(t * FPS), shape, skin, views, tanks))
        film.close()
        print(f"wrote {argv[1]}: {seconds:.0f} s from {t0:.1f} s of the track")
    elif cmd == "piece":                                       # OUT [T0|best] [SECONDS] [WIDE metres] [PIXELS] [FPS] [FISH]: a piece of one TV, enlarged
        seconds, wide = (float(argv[3]) if len(argv) > 3 else 20.0), (float(argv[4]) if len(argv) > 4 else .62)
        px, fps, fish = (int(argv[5]) if len(argv) > 5 else 1280), (int(argv[6]) if len(argv) > 6 else 30), (int(argv[7]) if len(argv) > 7 else 0)
        t0, crop = piece(tr, seconds, fish, wide)
        if len(argv) > 2 and argv[2] != "best":
            t0 = float(argv[2])
            g = on_glass(tr, fish)[round(t0 * FPS):round((t0 + seconds) * FPS)]
            tall = wide * S.TANK["height"] / S.TANK["width"]
            crop = (float((g[:, 0].min() + g[:, 0].max()) / 2), float(max((g[:, 1].min() + g[:, 1].max()) / 2 + .02, -S.TANK["height"] / 2 + tall / 2)), wide)
        one_film(argv[1], tr, fish, t0, seconds, crop, (px, px * 9 // 16), fps)
        print(f"wrote {argv[1]}: {seconds:.0f} s from {t0:.1f} s, the piece {crop}")
    elif cmd == "close":
        pics, said = twelve(tr, int(argv[2]) if len(argv) > 2 else 0)
        F.save(sheet(pics, 4), argv[1])
        print("moments:", said)
    elif cmd == "compare":
        print("moments:", compare(tr, argv[1], int(argv[2]) if len(argv) > 2 else 0))
    elif cmd == "round":                                       # DIR: every picture a round of looking needs, from the kept track
        out = Path(argv[1])
        out.mkdir(parents=True, exist_ok=True)
        fish = 0
        shape_sheet(out / "shape.jpg")
        print("moments:", compare(tr, out / "compare.jpg", fish))
        a, b, c = find_moments(tr, fish)
        shape, tank = Shape(), Tank(S.SCREENS[fish])
        skin = F.Plain(np.zeros((shape.n, 3)), shape.faces, shape.colours)
        last = len(tr["X"]) - 1
        for name, m, side, back in (("turn", a, 1, 0), ("leave", b, 1, 27), ("face", c, 0, None)):
            if m is None:
                continue
            f0 = max(m[0] - 6, 0)
            frames = list(range(f0, min(f0 + 72, last), 3))                                         # 2.4 s at ten a second
            toward = None if back is None else tr["R"][min(m[0] + back, last), fish][:, 2]
            pics = close_frames(tr, fish, frames, min(m[0] + 20, last), side, size=(320, 180), tank=tank, shape=shape, skin=skin, toward=toward)
            F.save(sheet([_label(q, f"{f / FPS:.1f} {tr['do'][f, fish]}", 11) for q, f in zip(pics, frames)], 8), out / f"strip_{name}.jpg")
        t0 = best(tr)
        shape, skin, views, tanks = _setup((640, 360))
        F.save(np.concatenate([both(tr, round((t0 + dt) * FPS), shape, skin, views, tanks) for dt in (2.0, 9.0, 16.0)]), out / "tv.jpg")
        print(f"best 20 s from {t0:.1f}; pictures in {out}")
    elif cmd == "strip":                                       # T0 T1 [fps] [fish] [side]: a close strip, the camera at the fish's side at T0
        t0, t1 = float(argv[2]), float(argv[3])
        fps = float(argv[4]) if len(argv) > 4 else 10
        fish = int(argv[5]) if len(argv) > 5 else 0
        side = int(argv[6]) if len(argv) > 6 else 1
        frames = [round(t * FPS) for t in np.arange(t0, t1, 1 / fps)]
        pics = close_frames(tr, fish, frames, frames[len(frames) // 2], side, size=(384, 216))
        pics = [_label(p, f"{f / FPS:.1f} {tr['do'][f, fish]}", 12) for p, f in zip(pics, frames)]
        F.save(sheet(pics, 8), argv[1])
    else:
        raise SystemExit(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
