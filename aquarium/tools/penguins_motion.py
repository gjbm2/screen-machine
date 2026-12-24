"""The penguin pool's one thing that matters, moving: a Humboldt penguin as a body that swims only by what its own wings, feet, neck and trunk do
to the water (aquarium/service/world/swim.py, imported, not copied). Nothing here sets where a bird is or how fast it goes.

    aquarium/tools/builder_cpu.sh python -m aquarium.tools.penguins_motion check                    # the numbers: floats, dives, glides, turns
    aquarium/tools/builder_cpu.sh python -m aquarium.tools.penguins_motion chatter                  # no reflex answers its own last step
    aquarium/tools/builder_cpu.sh python -m aquarium.tools.penguins_motion judge OUT.jpg            # twelve moments as the film's camera would see them
    aquarium/tools/builder_cpu.sh python -m aquarium.tools.penguins_motion strip dive|pass|turn|hull OUT.jpg
    aquarium/tools/builder_cpu.sh python -m aquarium.tools.penguins_motion run 420 LOG.npz [birds] [seed]   # step the pool, no drawing; says what each TV saw
    aquarium/tools/builder_cpu.sh python -m aquarium.tools.penguins_motion stills LOG.npz OUT.jpg 12.0 14.5 ...   # both TVs at those seconds
    aquarium/tools/builder_cpu.sh python -m aquarium.tools.penguins_motion clip LOG.npz START OUT.mp4 [seconds]

What the bird is (aquarium/handover/penguins.md, and the film's frames): a buoyant, stiff spindle rowed by two flat blades. So:
- `Birds`: this view's adapter for swim.Pieces. Each bird is PER pieces, rewritten every step from the shape it makes:
  the body, NS stations along a middle line that is straight in the trunk and bends in the neck and at the tail (a look, a curl);
  each wing, STRIPS flat lifting plates on a shoulder hinge (flap, sweep, twist; the tip lags the root); each foot, one webbed plate on a leg.
  Its weight is less than the water's it pushes aside (BUOY): it floats, and whatever of it is lifted out of the water weighs what it weighs.
- `Reflex`: what a bird does with that body to get what it wants (a turn, a speed, a climb; or to stay afloat). It beats whole beats while it is
  slower than it wants and holds its wings when it is not: bursts and glides are the result. It steers with its head first.
- `Mind`: a few urges with their own clocks that choose what it wants (float, go under, come up, turn back, keep off things).
- `Pond`: all the birds on one Pieces and one Swim, with the pool of penguins_sketch.py round them (its floor, walls and surface as forces).
- Drawing: a plain grey bird (dark back, pale belly, wings and feet separate) through each TV's dome by the sketch's own rays, with its double
  in the surface; and through a flat pane beside the bird, as the film's camera stood, for judging against the film.

Metres, seconds, radians. A bird's axes are swim.py's: columns right, up, tail; the bill points to -z of the body. Numbers marked GUESS are that.
"""
from __future__ import annotations

import sys
from types import SimpleNamespace

import numpy as np

from aquarium.service.world import swim as W
from aquarium.tools import penguins_sketch as K

# ------------------------------------------------------------------------------------------------------------- the bird's shape
LEN = 0.65                                    # bill tip to tail tip
# the outline, measured on the film's side-on frame (0:50, the floating bird) and photographs 1 and 2: along (0 bill tip .. 1 tail tip), height,
# width, in lengths. A plump oval with a real head: the deepest part behind the middle, a blunt rear.
OUTLINE = np.array([
    (.000, .026, .014), (.040, .044, .028), (.085, .056, .040), (.100, .108, .088), (.130, .136, .108), (.170, .142, .114), (.210, .138, .116),
    (.260, .158, .140), (.320, .195, .172), (.380, .228, .200), (.440, .258, .228), (.550, .280, .250), (.670, .272, .243), (.790, .235, .210),
    (.850, .200, .178), (.910, .150, .130), (.955, .095, .085), (.985, .045, .055), (1.00, .014, .035)])
SAG = lambda tall: -.16 * np.clip(np.asarray(tall) - .12, 0, None) * LEN    # the belly is fuller than the back: each section's middle, down
STA = np.array([.03, .10, .17, .25, .34, .44, .54, .64, .74, .84, .93, .99])          # the body's pieces
NS = len(STA)
_E = np.concatenate([[0.0], (STA[1:] + STA[:-1]) / 2, [1.0]])
DS = np.diff(_E)
TALL, WIDE = (np.interp(STA, OUTLINE[:, 0], OUTLINE[:, k]) for k in (1, 2))
FULL = .62                                    # how much of its ellipse's box a section's flesh fills. With it the bird moves 5.2 kg (a Humboldt: 4 to 5)
PIVOT = float((TALL * WIDE * DS * STA).sum() / (TALL * WIDE * DS).sum())              # the middle of its bulk: the frame's origin
BUOY = 9.0                                    # newtons it is lighter than the water it moves, afloat with its lungs full: 16% of the bird stands out of
#                                               the water (the film: the back and the top of the head). GUESS
FEATHERS = 3.5                                # newtons of that which is the air in its feathers: what is left when it has breathed out to go under. GUESS
RIGHTING = .55                                # newton metres a radian of lean: that air is carried high, under the back's feathers. GUESS
SKIN = .0045                                  # friction on the wetted skin: a turbulent plate's at this size and speed. On the frontal area that is a
#                                               drag coefficient of .05. Not measured on a bird here: GUESS
CROSS = 1.0                                   # cross-flow drag of the body
SHED = 1.0                                    # the share of the theory's shedding along the tapering rear body
NECK, TRUNK, TAILB = 1.25, .35, .45           # a full curl: the neck's turn, the trunk's bend a length, the tail's turn (the film: the trunk hardly bends)
HN = lambda s: np.clip((.30 - s) / .16, 0, 1)                 # how much of the neck's turn has happened by here: the neck is the bend, the head is stiff
TB = lambda s: np.clip((s - .72) / .25, 0, 1)

SPAN = .25                                    # shoulder to wing tip: four tenths of the body's length in the film's frames
STRIPS = 4
AT = (np.arange(STRIPS) + .5) / STRIPS * SPAN + .012          # each strip's middle, out from the hinge
CHORD = np.array([.058, .067, .063, .045])    # the blade: long and narrow, widest before the middle, blunt at the tip. Area .0146 m2 a wing
HINGE = np.array([.070, -.045, (.42 - PIVOT) * LEN])           # the right shoulder: four tenths of the way along, on the flank
AXIS = .35                                    # of the chord: where the blade twists about
SLOPE = 4.2                                   # a strip's lift slope per radian (the pair's aspect ratio is about 6)
STALL = .95                                   # the most attached lift gives, as a force coefficient; less the more broadside the plate goes
PLATE = 1.15                                  # a plate broadside to the flow
LAG = .07                                     # beats by which the tip follows the root
REACH = np.radians(34)                        # how far it can bring its wings forward of their sweep: then they push ahead of its middle, and tip it
TILT = 1.0                                    # how much of that it leans a beating stroke's path by
SKEW, BOTTOM = .0735, .43                     # the downstroke is the shorter half (measured: .43 of the beat)
KEEL = (np.radians(-78), np.radians(18))      # afloat: the wings hang down (flap, sweep)
HELD = (np.radians(-28), np.radians(46))      # gliding and steering: out, drooped, swept
FOLD = (np.radians(-62), np.radians(80))      # gliding straight: laid back along the flanks

HIP = np.array([.034, -.045, (.94 - PIVOT) * LEN])
LEG = .095                                    # hip to the middle of the web
WEB = .0050                                   # m2, a foot spread
FOOT_SLOPE = 2.2
PER = NS + 2 * STRIPS + 2
RHO, G = W.RHO, W.G


def _unit(a):
    return a / np.maximum(np.linalg.norm(a, axis=-1, keepdims=True), 1e-12)


def middle(s, side, up, curl, arch):
    """The body's middle line at `s` (m,), for n birds: (place (n, m, 3), toward the tail, to the right, up). `side`, `up`: the head turned
    right and raised; `curl`: the whole bird curled to the right, -1..1; `arch`: both ends raised."""
    g = np.linspace(0, 1, 81)
    a = -(side + curl * NECK)[:, None] * HN(g) + curl[:, None] * (TRUNK * (g - .5) + TAILB * TB(g))
    e = -up[:, None] * HN(g) + arch[:, None] * (g - .5)
    T = np.stack([np.sin(a) * np.cos(e), np.sin(e), np.cos(a) * np.cos(e)], -1)
    P = np.concatenate([np.zeros((len(a), 1, 3)), np.cumsum((T[:, 1:] + T[:, :-1]) / 2, 1)], 1) * (g[1] * LEN)
    s = np.atleast_1d(np.asarray(s, float))

    def at(q, s=s):
        i = np.clip(np.searchsorted(g, s) - 1, 0, len(g) - 2)
        f = ((s - g[i]) / g[1]).reshape((1, -1) + (1,) * (q.ndim - 2))
        return q[:, i] + (q[:, i + 1] - q[:, i]) * f

    P = at(P) - at(P, np.array([PIVOT]))
    a, e = at(a), at(e)
    T = np.stack([np.sin(a) * np.cos(e), np.sin(e), np.cos(a) * np.cos(e)], -1)
    N = np.stack([np.cos(a), 0 * a, -np.sin(a)], -1)
    B = np.stack([-np.sin(a) * np.sin(e), np.cos(e), -np.cos(a) * np.sin(e)], -1)
    return P, T, N, B


def blade(sign, flap, sweep, twist):
    """A wing's axes for those angles (any shape): out along the span, from the leading edge to the trailing, and the face's normal (up at rest)."""
    cf, sf, cs, ss = np.cos(flap), np.sin(flap), np.cos(sweep), np.sin(sweep)
    span = np.stack([sign * cs * cf, cs * sf, ss], -1)
    chord = np.stack([-sign * ss * cf, -ss * sf, cs], -1)
    nor = np.stack([-sign * sf, cf, 0 * cf], -1)
    ct, st = np.cos(twist)[..., None], np.sin(twist)[..., None]
    return span, ct * chord - st * nor, ct * nor + st * chord


def stroke(phase, big, down, up, tilt=0.0):
    """The beat, measured on swimming penguins (Harada and Tanaka's fit, research note section 5), from the top of the downstroke at whole numbers:
    flap, sweep, twist. `big`: 0 the cruising stroke (38 degrees each way), 1 the stroke of a start or a dive (the film at 12 frames a second:
    thrown up and back through the surface, then down until it points at the floor; one such stroke takes about 0.7 s). `down`, `up`: how far the blade's leading edge is turned down in the middle of the downstroke and up in the middle of the upstroke
    (measured cruising: 31 and 11 degrees; a bird that is slow for its beat turns it further: Reflex). `tilt` (radians): the blade's path leant
    over, so that it goes down further forward than it comes up (positive), or goes down further back (negative: the film's diving bird throws
    its wings up and BACK through the surface and brings them down behind its middle, which lifts its tail and puts its head under)."""
    w = 2 * np.pi * (phase + SKEW * np.sin(np.pi * phase) ** 2)
    flap = np.radians(-3 - 17 * big) + np.radians(38 + 24 * big) * np.cos(w)
    sweep = np.radians(37) - np.radians(13) * np.cos(w + .16) - tilt * np.sin(w)
    twist = (up - down) / 2 - (up + down) / 2 * np.sin(w + .23)
    return flap, sweep, twist


class Birds:
    """`n` penguins in pieces[at]. Set the pose, then `shape()`. The pose is all there is: `phase` (beats), `mix` (n, 2: how far each wing is in the
    beat, left and right), `power` (n, 2), `big`, `feather` (n, 2: the blade's turn into the downstroke and the upstroke), `reach` (-1..1: beating, how far the stroke's path is leant, forward going down to raise the head, back going down to lower it; held, how far the wings are brought forward of their sweep either way), `held` (n, 2, 2: each wing's flap and sweep when it is not beating), `twist` (n, 2: each
    blade's leading edge up, added to the beat's), `look` (n, 2: the head right and up), `curl`, `arch`, `leg` (n, 2: each leg swung down and forward
    from trailing), `web` (n, 2: each foot's spread)."""

    POSE = ("phase", "mix", "power", "big", "feather", "reach", "held", "twist", "look", "curl", "arch", "leg", "web")

    def __init__(self, pieces: W.Pieces, at: slice, n=1):
        self.p, self.at, self.n = pieces, at, n
        self.phase, self.big, self.curl, self.arch, self.reach = np.full(n, .5), np.zeros(n), np.zeros(n), np.zeros(n), np.zeros(n)
        self.feather = np.tile(np.radians([31.0, 11.0]), (n, 1))
        self.mix, self.power, self.twist, self.look = np.zeros((n, 2)), np.ones((n, 2)), np.zeros((n, 2)), np.zeros((n, 2))
        self.held = np.tile(np.array(KEEL), (n, 2, 1))
        self.leg, self.web = np.zeros((n, 2)), np.full((n, 2), .6)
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
        lost = lambda m: np.concatenate([np.maximum(m[:-1] - m[1:], 0), m[-1:]])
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
        for f in W.Pieces.FIELDS:
            getattr(pieces, f)[at] = np.tile(k[f], n)
        self.base = {f: np.tile(k[f], n) for f in ("kn", "kb", "kt", "ln", "lb", "sn", "sb")}
        self.slope = np.tile(slope, n)
        self.volume = np.tile(k["mu"] / RHO, n)
        self.half = np.tile(np.concatenate([h / 2, np.full(2 * STRIPS + 2, .012)]), n)       # each piece's half height, for the surface and the floor
        self.side = np.tile(np.concatenate([w / 2, np.full(2 * STRIPS + 2, .012)]), n)
        self.mass = float(k["mu"].sum())
        self.was, self.attack = None, np.zeros(n * PER)
        self.shape()

    def pose(self) -> dict:
        return {k: getattr(self, k).copy() for k in self.POSE}

    def wings(self, lag=AT / SPAN):
        """Each wing's flap, sweep and twist at each strip: (n, 2, len(lag)). The beat's twist grows from nothing at the shoulder (the blade is
        held there) to its full angle at seven tenths of the span and a little more at the tip; a steering twist turns the whole blade."""
        f, s, t = stroke(self.phase[:, None, None] - LAG * np.asarray(lag)[None, None], self.big[:, None, None], self.feather[:, 0, None, None], self.feather[:, 1, None, None], REACH * TILT * self.reach[:, None, None])
        m = self.mix[:, :, None]
        f = np.radians(-3 - 17 * self.big)[:, None, None] + (f - np.radians(-3 - 17 * self.big)[:, None, None]) * self.power[:, :, None]
        return m * f + (1 - m) * self.held[:, :, 0, None], m * s + (1 - m) * (self.held[:, :, 1, None] - REACH * np.abs(self.reach)[:, None, None]), m * t * np.clip(np.asarray(lag) / .7, 0, 1.15)[None, None] + self.twist[:, :, None]

    def shape(self, swim: W.Swim = None, who=None, dt=None, wet=None):
        """Write this step's pieces. With `swim`: the plates stall by how they met the water in the step just gone; `wet`: how much of each piece
        is under water (what is in the air neither lifts nor drags)."""
        n = self.n
        r, t, nn, bb = (np.zeros((n, PER, 3)) for _ in range(4))
        r[:, :NS], t[:, :NS], nn[:, :NS], bb[:, :NS] = middle(STA, self.look[:, 0], self.look[:, 1], self.curl, self.arch)
        r[:, :NS] += bb[:, :NS] * SAG(TALL)[None, :, None]
        fl, sw, tw = self.wings()
        for side, sign in ((0, -1.0), (1, 1.0)):
            span, chord, nor = blade(sign, fl[:, side], sw[:, side], tw[:, side])
            f = slice(NS + side * STRIPS, NS + (side + 1) * STRIPS)
            r[:, f] = HINGE * [sign, 1, 1] + span * AT[None, :, None] + chord * ((.5 - AXIS) * CHORD)[None, :, None]
            t[:, f], nn[:, f], bb[:, f] = chord, nor, span
            a = self.leg[:, side]
            d = np.stack([0 * a, -np.sin(a), np.cos(a)], 1)
            g = NS + 2 * STRIPS + side
            r[:, g], t[:, g], nn[:, g], bb[:, g] = HIP * [sign, 1, 1] + LEG * d, d, np.stack([0 * a, np.cos(a), np.sin(a)], 1), (1.0, 0.0, 0.0)
        p, at = self.p, self.at
        r, t, nn, bb = (a.reshape(-1, 3) for a in (r, t, nn, bb))
        wet = np.ones(n * PER) if wet is None else wet
        web = np.ones((n, PER))
        web[:, NS + 2 * STRIPS:] = self.web
        web = web.ravel()
        for f in ("kb", "kt", "lb", "sn", "sb"):
            getattr(p, f)[at] = self.base[f] * wet
        p.kn[at] = self.base["kn"] * wet * web
        ln = self.base["ln"] * wet * web
        if swim is not None and self.was is not None:
            R, xi = swim.R[who], swim.xi[who]
            v = (np.einsum("fji,fj->fi", R, xi[:, :3])[:, None] + np.cross(np.einsum("fji,fj->fi", R, xi[:, 3:])[:, None], self.was.reshape(n, PER, 3))).reshape(-1, 3)
            v = v + (r - self.was) / dt
            vt, vn = np.einsum("ei,ei->e", v, p.t[at]), np.einsum("ei,ei->e", v, p.n[at])
            q = np.maximum(vt ** 2 + vn ** 2, 1e-9)
            self.attack = np.arctan2(vn, np.abs(vt))
            want = self.slope * np.abs(vt * vn) / q
            most = STALL * np.abs(vt) / np.sqrt(q)
            ln = ln * np.where(want > most, most / np.maximum(want, 1e-9), 1.0)
        p.ln[at] = ln
        self.was = r.copy()
        p.r[at], p.t[at], p.n[at], p.b[at] = r, t, nn, bb


class Reflex:
    """What a penguin does with its body to get what it wants. In: `turn` (radians a second, positive to the right), `speed` (m/s), `climb`
    (radians: the slope of its path) and `afloat` (it means to stay at the surface); `head` (afloat: its head up, or down to look under).
    Each step: `sense(swim, who, dt)`, `act(dt, wet)`.

    - speed, under water: it beats, a whole beat at a time, faster and with a bigger stroke the further it is below the speed it wants, and when
      it is going fast enough it stops at the bottom of a stroke. Wings that are not beating are held out and drooped while it is steering,
      and laid back along the flanks when it has been going straight for a moment.
    - up and down: the head goes first (the neck raised or lowered), the feet behind it are the elevator, and both blades' leading edges turn
      with it. Beating, it leans the stroke's path: to put its head down the blades go down further back, behind its middle, and come up
      further forward, so every stroke lifts its tail (a level stroke pushes at its middle and cannot tip it). Gliding, it brings its held
      wings forward so that their push comes ahead of its middle. It holds its PATH: being light, it finds the nose-down angle that keeps
      it from floating up.
    - turning: the head turns into the turn; beating, the outer wing beats harder; a hard turn is a curl of the neck with the inner wing
      stopped and thrown out flat against the water as a brake, while the outer wing rows on, and the bird swings round the held wing
      (the film at 8 frames a second, 0:57.4 to 0:58.9).
    - its back up: one blade's leading edge up and the other's down.
    - the air it holds: afloat its lungs are full; to go under it breathes out, and is then lighter than the water only by its feathers' air.
    - afloat: wings hung down as keels, the feet paddling in turn, each web spread on the way back and closed on the way forward; it turns by
      paddling harder on one side.
    """

    def __init__(self, body: Birds):
        self.b = body
        n = body.n
        self.turn, self.speed, self.climb = np.zeros(n), np.zeros(n), np.zeros(n)
        self.afloat, self.head = np.ones(n, bool), np.full(n, .35)
        self.beating, self.hz, self.straight = np.zeros(n, bool), np.full(n, 2.0), np.zeros(n)
        self.u, self.fwd, self.aoa, self.paddle, self.tip = np.zeros(n), None, np.zeros(n), np.zeros(n), np.zeros(n)
        self.air = np.ones(n)                              # how full its lungs are
        self.k_pitch, self.k_rate, self.k_path, self.k_trim = 2.2, .45, .5, .5
        self.steer, self.k_turn = 2.2, .35                 # radians a second a full lean is good for; how hard it corrects a turn that is off
        self.work, self.k_feather = np.radians([14.0, 12.0]), 8.0   # the angle the blade works at, going down and going up; how fast it gives
        self.press_most = .21                              # radians the working angles are shifted by, at most, to push it up or down
        self.ready, self.exhale = 1.0, .5                  # the first beat waits until its lungs are this empty; seconds it takes to breathe out
        self.brake_pose = (np.radians(-10), np.radians(15))   # the inner wing in a hard turn: flap, sweep
        self.row = 0.0                                     # how big a stroke the outer wing rows with in a hard turn (0: as its speed asks)
        self.first = .72                                   # where in the beat a first stroke starts: .72 the wings rise to the top first; .5 from hanging

    def sense(self, swim: W.Swim, who, dt):
        R, xi = swim.R[who], swim.xi[who]
        fwd = -R[:, :, 2]
        if self.fwd is None:
            self.fwd, self.nose, self.rise, self.vel = fwd.copy(), fwd[:, 1].copy(), xi[:, 1].copy(), xi[:, :3].copy()
        k = min(dt / .25, 1.0)
        self.fwd += (fwd - self.fwd) * k
        self.fwd /= np.linalg.norm(self.fwd, axis=1)[:, None]
        self.vel += (xi[:, :3] - self.vel) * k
        self.now = np.einsum("fi,fi->f", xi[:, :3], fwd)
        self.u += (self.now - self.u) * min(dt / .4, 1.0)
        self.pitch = np.arcsin(np.clip(self.fwd[:, 1], -1, 1))
        self.path = np.arctan2(self.vel[:, 1], np.maximum(np.hypot(self.vel[:, 0], self.vel[:, 2]), .15))
        self.roll = np.arcsin(np.clip(R[:, 1, 0], -1, 1))                    # how far the right side is raised
        rates = np.einsum("fji,fj->fi", R, xi[:, 3:])                        # about its own axes: nose up, to the left, right side up
        self.rates = rates if getattr(self, "rates", None) is None else self.rates + (rates - self.rates) * min(dt / .06, 1.0)
        self.swim, self.who = swim, who

    def act(self, dt, wet=None):
        b, fly = self.b, ~self.afloat
        want = np.where(fly, np.maximum(self.speed, 0), 0.0)
        short = np.clip((want - self.u) / np.maximum(want, .2), 0, 1)        # how far below the speed it wants
        # beats and glides
        right = -self.rates[:, 1]
        lean = np.clip(self.turn / self.steer + self.k_turn * (self.turn - right), -1, 1)
        hard = np.sign(lean) * np.clip((np.abs(lean) - .45) / .55, 0, 1)
        hard = np.where(fly, hard, 0.0)
        brake = np.stack([np.clip(-hard, 0, 1), np.clip(hard, 0, 1)], 1)     # the inner wing in a hard turn
        before = np.floor(b.phase - BOTTOM)
        self.hz += (np.clip(1.49 + .36 * want + .6 * short, 1.4, 2.8) * (1 - .25 * b.big) - self.hz) * min(dt / .3, 1)   # the measured line, quicker when it is
        #                                                                       well short of its speed; a big stroke is a slow one
        b.phase += np.where(self.beating, self.hz * dt, 0.0)
        bottom = self.beating & (np.floor(b.phase - BOTTOM) > before)             # the end of a downstroke
        self.beating &= ~(bottom & (((self.u > 1.03 * want) & (np.abs(hard) < .5)) | ~fly))
        start = ~self.beating & fly & (self.air < self.ready) & ((self.now < .82 * want) | (np.abs(hard) > .5))   # in a hard turn the outer wing rows it round
        b.phase[start] = self.first                                          # the wings rise to the top, then the first downstroke
        self.beating |= start
        b.big += (np.where(self.beating, np.maximum(short, self.row * np.abs(hard)), 0.0) - b.big) * min(dt / .25, 1)
        # the blade gives to the water: on each stroke its leading edge turns into the stroke until the blade meets the water at its working
        # angle (felt at seven tenths of the span, on the step just gone). Before a first beat it starts from where a cruising bird's is.
        felt = (b.attack.reshape(b.n, PER)[:, [NS + 2, NS + STRIPS + 2]] * b.mix).sum(1) / np.maximum(b.mix.sum(1), .1)
        down = (b.phase % 1) < BOTTOM
        on = self.beating & (b.mix.max(1) > .85)
        press = np.clip(.35 * self.tip, -self.press_most, self.press_most)                            # to go down it works the upstroke harder and the downstroke lighter
        b.feather[:, 0] += np.where(on & down, self.k_feather * (-felt - (self.work[0] + press)) * dt, 0.0)
        b.feather[:, 1] += np.where(on & ~down, self.k_feather * (felt - (self.work[1] - press)) * dt, 0.0)
        b.feather[:] = np.clip(b.feather, 0, np.radians([70.0, 55.0]))
        # the turn
        b.curl += np.clip(hard - b.curl, -5 * dt, 5 * dt)
        mix = np.where(self.beating[:, None], 1.0, 0.0) * (brake < .05)
        b.mix += np.clip(mix - b.mix, -dt / .16, dt / .12)
        b.power += (np.stack([1 + .3 * lean, 1 - .3 * lean], 1) - b.power) * min(dt / .2, 1)
        # up and down: hold the path
        err = self.climb - self.path
        self.aoa = np.where(fly, np.clip(self.aoa + self.k_trim * err * dt, -.6, .3), 0.0)
        tip = self.tip = self.k_pitch * (self.climb + self.k_path * err + self.aoa - self.pitch) - self.k_rate * self.rates[:, 0]
        tilt = 1.4 * (self.roll - .22 * lean) + .35 * self.rates[:, 2]       # belly to the inside of a turn: the right side raised, turning right
        trim = np.clip(.5 * tip, -.5, .5)
        b.reach += np.clip(np.where(fly, np.clip(.9 * tip, -1, 1), 0.0) - b.reach, -6 * dt, 6 * dt)   # the stroke leant over when it must tip itself
        still = 1 - b.mix                                                    # a held blade is turned as a whole; a beating one by its working angles
        twist = (trim[:, None] * still + np.stack([tilt, -tilt], 1)) * (1 - brake) + brake * np.radians(62)
        twist = np.where(fly[:, None], np.clip(twist, -1.1, 1.1), 0.0)
        b.twist += np.clip(twist - b.twist, -8 * dt, 8 * dt)
        # wings that are not beating: keels afloat; out while steering; back when it has been going straight
        calm = (np.abs(lean) < .25) & (np.abs(tip) < .5) & ~self.beating
        self.straight = np.where(calm, self.straight + dt, 0.0)
        fold = (self.straight > .35)[:, None] & (brake < .05)
        held = np.where(self.afloat[:, None, None], KEEL, np.where(fold[:, :, None], FOLD, HELD))
        held = np.where((brake > .05)[:, :, None] & fly[:, None, None], self.brake_pose, held)
        b.held += np.clip(held - b.held, -7 * dt, 7 * dt)
        # the head, the trunk, the feet
        look = np.stack([np.clip(.55 * lean, -.55, .55), np.where(fly, np.clip(.5 * tip, -.45, .30), self.head)], 1)
        b.look += np.clip(look - b.look, -5 * dt, 5 * dt)
        b.arch += (np.where(fly, np.clip(.12 * tip, -.12, .12), 0.0) - b.arch) * min(dt / .3, 1)
        going = self.afloat & (self.speed > .02)
        self.paddle += np.where(going, 2.3 * np.clip(self.speed / .35, .4, 1.4), 0.0) * dt
        w = 2 * np.pi * self.paddle
        reach = .70 * np.where(going, 1.0, 0.0)[:, None] * np.stack([1 + .7 * lean, 1 - .7 * lean], 1).clip(0, 1.7)
        swing = np.stack([np.sin(w), -np.sin(w)], 1)
        back = np.stack([-np.cos(w), np.cos(w)], 1)                           # positive while that leg is going back
        leg_afloat, web_afloat = 1.25 + reach * swing, np.where(going[:, None], .6 + .4 * np.tanh(4 * back), .5)
        leg_fly = np.clip(-.6 * tip, -.55, .55)[:, None] * np.ones((1, 2))
        web_fly = np.clip(.25 + .5 * np.abs(tip)[:, None] + brake, .25, 1.0)
        b.leg += np.clip(np.where(self.afloat[:, None], leg_afloat, leg_fly) - b.leg, -9 * dt, 9 * dt)
        b.web += np.clip(np.where(self.afloat[:, None], web_afloat, web_fly) - b.web, -12 * dt, 12 * dt)
        self.air += np.clip(np.where(fly, .0, 1.0) - self.air, -dt / self.exhale, dt / .8)   # it breathes out to go under, and in again at the top
        self.swim.sink[self.who] = -(FEATHERS + (BUOY - FEATHERS) * self.air)
        b.shape(self.swim, self.who, dt, wet)


# ------------------------------------------------------------------------------------------------------------- the pool

def layout():
    """The sketch's pool and its two windows: (pool, {screen: pane}, settings). The panes and their eye are the sketch's K.panes(), which is
    aquarium/service/panes.py with this view's two eye numbers (written once, at the top of penguins_sketch.py)."""
    a = SimpleNamespace(width=960, ring=K.RING, glass=K.GLASS, bulge=K.BULGE, deep=K.RIM_DEEP, marker=False)
    real = K.panes()[0]
    tvs = {}
    for name in ("south-screen", "north-screen"):
        p = dict(real[name])
        assert abs(p["ll"][2]) < 1e-6 and abs(p["eye"][2] - K.EYE_BACK) < 1e-6, "the sketch takes the panes to lie in z = 0"
        tvs[name] = p
    g = Glass(tvs["south-screen"], a)
    return K.Pool(g.gc[1], a.deep), tvs, a


class Mind:
    """What each bird wants, from a few urges with their own clocks. No bird knows of the windows or of a viewer. Numbers here go to the scene's
    file in the next stage; for this stage they are set a little busier than a pool is (more time under water), and say so."""

    UNDER = 9.0            # seconds afloat, on average, before it goes under
    BOUT = (5.0, 13.0)     # seconds under water
    BACK = 11.0            # seconds, on average, between turning back on itself under water
    LOOK = 7.0             # seconds between putting its head under to look, afloat

    def __init__(self, n, pool, rng):
        self.n, self.pool, self.rng = n, pool, rng
        self.mode = np.zeros(n, int)                   # 0 afloat, 1 under water, 2 coming up
        self.head = rng.uniform(-np.pi, np.pi, n)
        self.deep, self.until, self.fast, self.peer = np.full(n, .5), np.zeros(n), np.full(n, 1.2), np.zeros(n)
        self.side = np.zeros(n, int)
        self.events = []                               # (second, bird, what): for finding moments afterwards

    def clear(self, x, z, yaw, reach, under):
        """`reach` ahead that way: how much room it has. Metres to the nearest rock, pipe or wall, less what it keeps clear of them; or, if the
        water there is too shallow for it, how much too shallow (negative)."""
        p = np.array([[x + reach * np.sin(yaw), self.pool.top - .25, z - reach * np.cos(yaw)]])
        fl, rk, pipe, wall = (float(q[0]) for q in self.pool.parts(p))
        near = -(self.pool.deep + .38) - p[0, 2]       # the domes stand a third of a metre into the pool
        water = fl / .6 + .25
        return min(min(rk, pipe, wall, near) - (.75 if under else .45), water - (.85 if under else .30))

    def think(self, t, dt, X, R, reflex: Reflex):
        rng, top = self.rng, self.pool.top
        for i in range(self.n):
            x, y, z = X[i]
            f = reflex.fwd[i]
            yaw = float(np.arctan2(f[0], -f[2]))
            floor = float(self.pool.floor(np.array([x]), np.array([z]))[0])
            water = top - floor
            m = self.mode[i]
            if m == 0:
                if rng.random() < dt / self.UNDER and water > .9:
                    self.mode[i], self.until[i] = 1, t + rng.uniform(*self.BOUT)
                    self.head[i] = yaw + rng.uniform(-.9, .9)
                    self.deep[i], self.fast[i] = rng.uniform(.35, .85) * min(water, 1.5), rng.uniform(1.0, 1.7)
                    self.events.append((t, i, "dive"))
                if rng.random() < dt / self.LOOK:
                    self.peer[i] = t + rng.uniform(1.5, 4.0)
                if rng.random() < dt / 6.0:
                    self.head[i] += rng.uniform(-.8, .8)
            elif m == 1:
                if t > self.until[i]:
                    self.mode[i] = 2
                    self.events.append((t, i, "rise"))
                elif rng.random() < dt / self.BACK:
                    self.head[i] = yaw + rng.choice([-1, 1]) * rng.uniform(2.2, 3.1)
                    self.events.append((t, i, "back"))
                elif rng.random() < dt / 2.5:
                    self.head[i] += rng.uniform(-.5, .5)
                    self.deep[i] = float(np.clip(self.deep[i] + rng.uniform(-.25, .25), .3, .85 * water))
                self.deep[i] = min(self.deep[i], max(water - .30, .2))
            elif y > top - .14:
                self.mode[i] = 0
                self.events.append((t, i, "up"))
            # things in the way: floor, banks, rocks, walls. It turns to the side with more room, and the nearer the thing the harder
            under = self.mode[i] == 1
            reach = 1.3 if under else .7
            if self.clear(x, z, yaw, reach, under) < 0:
                if self.side[i] == 0:                  # it keeps to the side it chose until it is clear
                    self.side[i] = 1 if self.clear(x, z, yaw + .9, reach, under) > self.clear(x, z, yaw - .9, reach, under) else -1
                    self.events.append((t, i, "wall"))
                self.head[i] = yaw + 1.9 * self.side[i]
            else:
                self.side[i] = 0
            err = (self.head[i] - yaw + np.pi) % (2 * np.pi) - np.pi
            most = 3.2 if under else 1.0
            reflex.turn[i] = float(np.clip(1.6 * err, -most, most))
            reflex.afloat[i] = self.mode[i] == 0
            if self.mode[i] == 0:
                reflex.speed[i], reflex.climb[i] = .30, 0.0
                reflex.head[i] = -.45 if t < self.peer[i] else .40
            elif under:
                reflex.speed[i] = self.fast[i] * (.6 if abs(err) > 1.2 else 1.0)
                reflex.climb[i] = float(np.clip(1.3 * (top - self.deep[i] - y), -.5, .45))
            else:
                reflex.speed[i], reflex.climb[i] = 0.0, .22


class Pond:
    """All the pool's birds on one Pieces and one Swim, stepped together. The surface, the floor and the near wall are forces on the pieces that
    meet them: what stands out of the water has no lift from it and no drag, and weighs what it weighs."""

    DT, THINK = 1 / 120, 12

    def __init__(self, n=1, seed=0, pool=None, mind=True, at=None, yaw=None):
        self.pool = pool or layout()[0]
        self.rng = rng = np.random.default_rng(seed)
        self.n, self.t, self.tick = n, 0.0, 0
        self.p = W.Pieces(np.repeat(np.arange(n), PER))
        self.b = Birds(self.p, slice(0, n * PER), n)
        X = np.zeros((n, 3))
        for i in range(n):
            for _ in range(200):
                x, out = rng.uniform(-5.5, 6.5), rng.uniform(.8, 9.0)
                z = -(self.pool.deep + out)
                if self.pool.top - float(self.pool.floor(np.array([x]), np.array([z]))[0]) > .9:
                    break
            X[i] = x, self.pool.top - .04, z
        if at is not None:
            X[:] = at
        yaw = rng.uniform(-np.pi, np.pi, n) if yaw is None else np.broadcast_to(np.asarray(yaw, float), (n,))
        R = np.stack([np.stack([np.cos(yaw), 0 * yaw, np.sin(yaw)], 1), np.tile([0.0, 1.0, 0.0], (n, 1)), np.stack([-np.sin(yaw), 0 * yaw, np.cos(yaw)], 1)], 2)
        self.swim = W.Swim(self.p, X, R, sink=np.full(n, -BUOY), righting=np.full(n, RIGHTING))
        self.reflex, self.who = Reflex(self.b), np.arange(n)
        self.mind = Mind(n, self.pool, rng) if mind else None
        if self.mind:
            self.mind.head = yaw.copy()
        self.wet = np.ones(n * PER)
        self.rows = np.arange(n * PER).reshape(n, PER)

    def push(self):
        """Newtons on each piece from the air, the floor and the near wall; and how wet each piece is."""
        sw, p, b = self.swim, self.p, self.b
        o = p.owner
        at = sw.X[o] + np.einsum("eij,ej->ei", sw.R[o], p.r)
        v = sw.xi[o, :3] + np.cross(sw.xi[o, 3:], at - sw.X[o])
        push = np.zeros_like(at)
        out = np.clip((at[:, 1] + b.half - self.pool.top) / (2 * b.half), 0, 1)
        push[:, 1] -= RHO * G * b.volume * out                                # no water there to hold it up
        self.wet = 1 - out
        share = b.mass * G / 4
        deep = self.pool.floor(at[:, 0], at[:, 2]) - (at[:, 1] - b.half)
        on = deep > 0
        push[on, 1] += np.maximum(share * deep[on] / .02 - 25.0 * v[on, 1], 0)
        push[on, 0] -= 8.0 * v[on, 0]
        push[on, 2] -= 8.0 * v[on, 2]
        deep = at[:, 2] + b.side + self.pool.deep + .34
        on = deep > 0
        push[on, 2] -= np.maximum(share * deep[on] / .02 + 25.0 * v[on, 2], 0)
        return push

    def step(self):
        dt = self.DT
        m, sw = self.reflex, self.swim
        m.sense(sw, self.who, dt)
        if self.mind and self.tick % self.THINK == 0:
            self.mind.think(self.t, dt * self.THINK, sw.X, sw.R, m)
        m.act(dt, self.wet)
        sw.step(dt, push=self.push())
        self.t += dt
        self.tick += 1

    def state(self):
        return {"X": self.swim.X.copy(), "R": self.swim.R.copy(), **self.b.pose()}


# ------------------------------------------------------------------------------------------------------------- the grey bird

RINGS = OUTLINE[:, 0]
AROUND = 14
EDGE = np.array([0, .25, .5, .75, .93, 1.0])                 # along the blade, of the span
EDGE_CHORD = np.array([.050, .064, .068, .062, .046, .018])
DARK, PALE, WING, FOOT = (.045, .045, .05), (.62, .62, .60), (.035, .035, .04), (.10, .09, .08)


def _topology():
    nr, na = len(RINGS), AROUND
    i, j = np.meshgrid(np.arange(nr - 1), np.arange(na), indexing="ij")
    a, b, c, d = i * na + j, i * na + (j + 1) % na, (i + 1) * na + j, (i + 1) * na + (j + 1) % na
    faces = [np.concatenate([np.stack([a, b, d], -1), np.stack([a, d, c], -1)]).reshape(-1, 3)]
    u = 2 * np.pi * np.arange(na) / na
    s = np.repeat(RINGS, na)
    back = np.tile(np.sin(u), nr) > np.where(s < .21, -.50, np.where(s > .93, -1.1, .22))             # the head is dark but for the throat; the back to just above the middle
    col = [np.where(back[:, None], DARK, PALE)]
    first = nr * na
    for side in (0, 1):                                                       # a blade: leading and trailing edge at each of EDGE
        k = np.arange(len(EDGE) - 1)
        le, te = first + 2 * k, first + 2 * k + 1
        faces.append(np.concatenate([np.stack([le, te, te + 2], -1), np.stack([le, te + 2, le + 2], -1)]))
        col.append(np.tile(WING, (2 * len(EDGE), 1)))
        first += 2 * len(EDGE)
    for side in (0, 1):                                                       # a foot: hip, ankle (its two sides, top and sole), three toes
        h, a0, a1, up, lo, t0, t1, t2 = first + np.arange(8)
        faces.append(np.array([[h, a0, up], [h, up, a1], [h, a0, lo], [h, lo, a1], [a0, t0, t1], [a0, t1, up], [up, t1, a1], [a1, t1, t2],
                               [a0, t1, lo], [lo, t1, a1]]))
        col.append(np.tile(FOOT, (8, 1)))
        first += 8
    return np.concatenate(faces), np.concatenate(col)


FACES, COLOURS = _topology()


def points(pose: dict, i=0):
    """The grey bird's points in its own axes, from the same pose and the same functions the physics uses."""
    one = lambda k: np.asarray(pose[k][i])[None]
    P, T, N, B = (a[0] for a in middle(RINGS, one("look")[:, 0], one("look")[:, 1], one("curl"), one("arch")))
    u = 2 * np.pi * np.arange(AROUND) / AROUND
    h, w = OUTLINE[:, 1] * LEN / 2, OUTLINE[:, 2] * LEN / 2
    belly = 1.0
    out = [(P[:, None] + N[:, None] * (w[:, None] * np.cos(u)[None])[..., None] + B[:, None] * (h[:, None] * np.sin(u)[None] * belly + SAG(OUTLINE[:, 1])[:, None])[..., None]).reshape(-1, 3)]
    b = SimpleNamespace(**{k: np.asarray(pose[k][i])[None] for k in Birds.POSE})
    fl, sw, tw = Birds.wings(b, EDGE)
    for side, sign in ((0, -1.0), (1, 1.0)):
        span, chord, nor = blade(sign, fl[0, side], sw[0, side], tw[0, side])
        root = HINGE * [sign, 1, 1]
        le = root + span * (EDGE * SPAN + .012)[:, None] - chord * (AXIS * EDGE_CHORD)[:, None]
        te = root + span * (EDGE * SPAN + .012)[:, None] + chord * ((1 - AXIS) * EDGE_CHORD)[:, None]
        out.append(np.stack([le, te], 1).reshape(-1, 3))
    for side, sign in ((0, -1.0), (1, 1.0)):
        a, web = float(pose["leg"][i][side]), float(pose["web"][i][side])
        d, x, up = np.array([0, -np.sin(a), np.cos(a)]), np.array([1.0, 0, 0]), np.array([0, np.cos(a), np.sin(a)])
        hip = HIP * [sign, 1, 1] - .02 * d
        ankle = hip + .055 * d
        toes = ankle + .085 * d
        out.append(np.stack([hip, ankle - .013 * x, ankle + .013 * x, ankle + .012 * up, ankle - .012 * up,
                             toes - (.014 + .030 * web) * x, toes + .010 * d, toes + (.014 + .030 * web) * x]))
    return np.concatenate(out)


# ------------------------------------------------------------------------------------------------------------- through the glass

class Glass:
    """One TV's porthole: where a point in the pool is seen on the TV, by the sketch's own rays (the bore, the dome's bend)."""

    def __init__(self, pane, a):
        from aquarium.service import views
        self.pane, self.a, self.eye = pane, a, np.asarray(pane["eye"], float)
        mid, tall = pane["mid"], pane["width"] * views.ASPECT
        self.rc = np.array([mid[0], mid[1] + tall / 2 - K.RING_TOP - a.ring / 2])
        even = (self.eye[:2] - self.rc) * a.deep / self.eye[2]
        self.gc = np.array([*(self.rc + K.LEAN * even * np.array([1, 0.0])), -a.deep])

    def ray(self, o2):
        o = np.concatenate([o2, np.zeros((len(o2), 1))], 1)
        d = _unit(o - self.eye)
        return o, *K.dome(o, d, self.gc, self.a.glass, self.a.bulge)

    def seen(self, P):
        """For points in the pool: (where a flat picture through the pane must have them to draw them where the dome shows them, which are seen)."""
        P = np.asarray(P, float)
        o2 = self.rc + (self.eye[:2] + (P[:, :2] - self.eye[:2]) * (self.eye[2] / (self.eye[2] - P[:, 2]))[:, None] - self.rc) * .55

        def miss(o2):
            o, ph, dw = self.ray(o2)
            rel = P - ph
            along = np.einsum("ei,ei->e", rel, dw)
            return rel - along[:, None] * dw, o, ph, along

        e = 1e-3
        for _ in range(9):
            r0, _, _, _ = miss(o2)
            jx, jy = ((miss(o2 + np.array(d) * e)[0] - r0) / e for d in ((1, 0), (0, 1)))
            a, b, c = (jx * jx).sum(1), (jx * jy).sum(1), (jy * jy).sum(1)
            gx, gy = -(jx * r0).sum(1), -(jy * r0).sum(1)
            det = np.maximum(a * c - b * b, 1e-12)
            step = np.stack([(c * gx - b * gy) / det, (a * gy - b * gx) / det], 1)
            o2 = o2 + step * np.minimum(1.0, .15 / np.maximum(np.linalg.norm(step, axis=1), 1e-9))[:, None]
        r0, o, ph, along = miss(o2)
        ok = (np.linalg.norm(r0, axis=1) < .004 + .004 * along) & (along > 0) & np.isfinite(o2).all(1)
        way = _unit(o - self.eye)
        far = np.linalg.norm(o - self.eye, axis=1) + np.linalg.norm(ph - o, axis=1) + along
        V = self.eye + way * far[:, None]
        V[~ok] = self.eye + np.array([0, 0, 1.0])                          # behind the eye: its triangles are not drawn
        return V, ok


def backdrop(name, pane, a):
    """The sketch's picture of one window with no bird (linear light), and which of its points are wall or rim. Kept: it takes a minute."""
    from aquarium.tools import scene_film as F

    def make():
        img, kind, _ = K.window(pane, a)
        return {"img": img, "kind": kind}
    return F.kept(f"penguins-window-{name}-{a.width}", make, K.__file__)


class Windows:
    """Both TVs: draws the pond's birds through each porthole."""

    def __init__(self, width=960):
        from aquarium.tools import scene_film as F
        self.F = F
        self.pool, self.tvs, a = layout()
        a.width = width
        self.size = (width, width * 9 // 16)
        self.glass = {n: Glass(p, a) for n, p in self.tvs.items()}
        self.back = {n: backdrop(n, p, a) for n, p in self.tvs.items()}
        self.water = F.Water(np.array([.80, .97, 1.0]), K.VEIL, K.LOSS)
        self.skin = F.Plain(points(Birds(W.Pieces(np.zeros(PER, int)), slice(0, PER)).pose()), FACES, COLOURS)

    def things(self, name, state):
        """What scene_film draws for one window: each bird in sight and its double in the surface, as the dome shows them."""
        g, top, out = self.glass[name], self.pool.top, []
        for i in range(len(state["X"])):
            X, R = state["X"][i], state["R"][i]
            if not g.seen(X + np.array([[0.0], [-.3], [.3]]) * R[:, 2])[1].any():
                continue
            P = points(state, i) @ R.T + X
            P[:, 1] = np.minimum(P[:, 1], top - .002)                         # what stands out of the water is not seen from below
            for Q in (P, P * [1, -1, 1] + [0, 2 * top, 0]):
                V, ok = g.seen(Q)
                if ok.any():
                    out.append((self.skin, V, R))
        return out

    def picture(self, name, state, t):
        back = self.back[name]
        wall = np.isin(back["kind"], (K.ROCKWALL, K.RIM))
        veil = np.broadcast_to(K.VEIL, back["img"].shape)
        pic = self.F.picture(self.things(name, state), self.tvs[name], t, lambda size, t, pane: (back["img"], veil), self.water, self.size).copy()
        srgb = self.F.CURVE[(np.clip(back["img"], 0, 1) ** .5 * 4095).astype(int)].astype(np.uint8)
        pic[wall] = srgb[wall]
        return pic

    def both(self, state, t):
        return np.concatenate([self.picture("south-screen", state, t), self.picture("north-screen", state, t)], 1)


# ------------------------------------------------------------------------------------------------------------- as the film's camera stood

class Camera:
    """A flat pane beside the bird: the film was taken through a flat panel by somebody who followed the bird with the camera. It stands still
    and turns to follow. The pool here is a flat pale floor and the surface from below, enough to read the bird's motion against."""

    def __init__(self, at, size=(640, 208), field=np.radians(44), floor=-1.5, top=0.0, below=0.0):
        from aquarium.tools import scene_film as F
        self.F, self.at, self.size, self.field, self.floor, self.top = F, np.asarray(at, float), size, field, floor, top
        self.below = np.array([0.0, -below, 0.0])                             # it frames the bird this far above the picture's middle
        self.aim = None
        self.water = F.Water(np.array([.80, .97, 1.0]), K.VEIL, K.LOSS)
        self.skin = F.Plain(points(Birds(W.Pieces(np.zeros(PER, int)), slice(0, PER)).pose()), FACES, COLOURS)

    def pane(self, target):
        target = target + self.below
        self.aim = target.copy() if self.aim is None else self.aim + (target - self.aim) * .35
        f = _unit(self.aim - self.at)
        right = _unit(np.cross(f, [0, 1.0, 0]))
        up = np.cross(right, f)
        w = 2 * np.tan(self.field / 2)
        h = w * self.size[1] / self.size[0]
        ll = self.at + f - right * w / 2 - up * h / 2
        return {"eye": self.at, "ll": ll, "lr": ll + right * w, "ul": ll + up * h}

    def background(self, size, t, pane):
        eye, ll, right, up, out, width, height, glass = self.F.frame(pane)
        u, v = np.meshgrid((np.arange(size[0]) + .5) / size[0], 1 - (np.arange(size[1]) + .5) / size[1])
        d = _unit(ll + right * (u * width)[..., None] + up * (v * height)[..., None] - eye)
        dy = d[..., 1]
        far = np.where(dy > 1e-4, (self.top - eye[1]) / np.maximum(dy, 1e-4), np.where(dy < -1e-4, (self.floor - eye[1]) / np.minimum(dy, -1e-4), 1e3))
        hit = eye + d * far[..., None]
        net = 1 - np.abs(np.sin(2.6 * hit[..., 0] + 1.4 * np.sin(1.9 * hit[..., 2] + .7 * t)) * np.sin(2.3 * hit[..., 2] + 1.2 * np.sin(2.1 * hit[..., 0] - .6 * t)))
        own = np.where(dy > 0, .55 + .3 * net ** 4, .62 + .25 * net ** 5)
        keep = np.exp(-K.LOSS * np.minimum(far, 60.0)[..., None])
        veil = np.broadcast_to(K.VEIL, keep.shape)
        return own[..., None] * keep + veil * (1 - keep), veil

    def picture(self, state, t, who=0):
        X = state["X"][who]
        pane = self.pane(X)
        things = []
        for i in range(len(state["X"])):
            P = points(state, i) @ state["R"][i].T + state["X"][i]
            P[:, 1] = np.minimum(P[:, 1], self.top - .002)
            things += [(self.skin, P, state["R"][i]), (self.skin, P * [1, -1, 1] + [0, 2 * self.top, 0], state["R"][i])]
        return self.F.picture(things, pane, t, self.background, self.water, self.size)


# ------------------------------------------------------------------------------------------------------------- one bird, for the checks and the judging

def alone(what, seconds, seed=1):
    """One bird in open water 1.6 m deep, with one urge fired by hand at second 1 (the pond's birds fire their own): the states at 60 a second.
    `what`: "dive" (afloat, then under to .45 m at 1.3 m/s, up again at 2.4), "pass" (under, gliding; it stops wanting speed at 3 and comes up),
    "turn" (under at 1.2 m/s, then turns back on itself at 4), "hull" (afloat, paddling)."""
    pool = SimpleNamespace(top=0.0, deep=0.0, floor=lambda x, z: np.full(np.shape(x), -1.6))
    w = Pond(1, seed, pool, mind=False, at=[0, -.04, -50.0], yaw=np.pi / 2)
    m, out, marks = w.reflex, [], {}
    m.speed[:] = .30
    for k in range(int(seconds * 120)):
        t = k / 120
        if what == "dive":
            m.afloat[:] = not (1.0 <= t < 2.4)
            if 1.0 <= t < 2.4:
                m.speed[:], m.climb[:] = 1.3, float(np.clip(1.3 * (-.45 - w.swim.X[0, 1]), -.5, .45))
            elif t >= 2.4:
                m.afloat[:] = w.swim.X[0, 1] > -.14
                m.speed[:], m.climb[:] = (.30, 0.0) if m.afloat[0] else (0.0, .22)
        elif what in ("pass", "turn"):
            m.afloat[:] = t < 1.0
            if t >= 1.0:
                m.speed[:], m.climb[:] = 1.25, float(np.clip(1.3 * (-.8 - w.swim.X[0, 1]), -.5, .45))
            if what == "pass" and t >= 3.4:
                m.speed[:], m.climb[:] = 0.0, .22
                m.afloat[:] = w.swim.X[0, 1] > -.14
            if what == "turn" and t >= 4.0:
                yaw = float(np.arctan2(m.fwd[0, 0], -m.fwd[0, 2]))
                err = (np.pi / 2 + 2.9 - yaw + np.pi) % (2 * np.pi) - np.pi
                m.turn[:] = float(np.clip(1.6 * err, -3.2, 3.2))
                m.speed[:] = 1.25 * (.6 if abs(err) > 1.2 else 1.0)
        w.step()
        if k % 2 == 1:
            s = w.state()
            s.update(t=w.t, u=float(m.now[0]), pitch=float(m.pitch[0]), beating=bool(m.beating[0]), roll=float(m.roll[0]), xi=w.swim.xi[0].copy())
            out.append(s)
    return out


def check():
    np.set_printoptions(precision=3, suppress=True)
    print(f"mass moved {Birds(W.Pieces(np.zeros(PER, int)), slice(0, PER)).mass:.2f} kg; lighter than water by {BUOY} N; pivot {PIVOT:.3f}")
    for what, seconds in (("hull", 8), ("dive", 6), ("pass", 7), ("turn", 7)):
        s = alone(what, seconds)
        print("---", what)
        for a in s[29::30]:
            X, f = a["X"][0], -a["R"][0][:, 2]
            print(f"t {a['t']:4.1f}  x {X[0]:6.2f} y {X[1]:6.3f} z {X[2] + 50:6.2f}  u {a['u']:5.2f}  pitch {np.degrees(a['pitch']):6.1f}  roll {np.degrees(a['roll']):6.1f}"
                  f"  yaw {np.degrees(np.arctan2(f[0], -f[2])):7.1f}  beat {int(a['beating'])} ph {a['phase'][0]:5.2f}  curl {a['curl'][0]:5.2f}  look {a['look'][0]}")


def chatter(seconds=20.0):
    """The plan's check (docs/AQUARIUM_DAY.md, "Using swim.py"): over a steady 20 s, the share of steps in which the step-to-step change of each
    control, and of the body's turning rates, reverses sign. Over 10 to 20 % is chatter: a reflex answering its own last step. Two steady
    states: under water at 1.25 m/s holding a depth (it beats and glides), and afloat paddling. Controls that only ever go one way in a beat
    (the phase) are left out; a control is counted only on steps in which it moved."""
    pool = SimpleNamespace(top=0.0, deep=0.0, floor=lambda x, z: np.full(np.shape(x), -1.6))
    worst = 0.0
    for what in ("under water", "afloat"):
        w = Pond(1, 1, pool, mind=False, at=[0, -.04, -50.0], yaw=np.pi / 2)
        m, b = w.reflex, w.b
        names = ("twist", "reach", "look", "feather", "leg", "web", "arch", "curl", "held", "mix", "power", "big")
        log = {k: [] for k in names + ("turning rates",)}
        for k in range(int((seconds + 6) * 120)):
            if what == "under water":
                m.afloat[:] = k < 120
                m.speed[:], m.climb[:] = (1.25, float(np.clip(1.3 * (-.8 - w.swim.X[0, 1]), -.5, .45))) if k >= 120 else (.3, 0.0)
            else:
                m.afloat[:], m.speed[:], m.climb[:] = True, .30, 0.0
            w.step()
            if k >= 6 * 120:
                for n in names:
                    log[n].append(np.ravel(getattr(b, n)).copy())
                log["turning rates"].append(w.swim.xi[0, 3:6].copy())
        print(f"--- {what}: share of steps on which each control turned back on itself (of the steps on which it moved)")
        for n, v in log.items():
            d = np.diff(np.array(v), axis=0)
            moving = (np.abs(d[1:]) > 1e-9) & (np.abs(d[:-1]) > 1e-9)
            rev = ((d[1:] * d[:-1]) < 0) & moving
            share = rev.sum(0) / np.maximum(moving.sum(0), 1)
            share = np.where(moving.mean(0) > .02, share, 0.0)
            worst = max(worst, float(share.max()))
            print(f"  {n:14s} {np.round(share, 3)}   moving on {np.round(moving.mean(0), 2)} of steps")
    print(f"worst {worst:.1%}: " + ("CHATTER" if worst > .10 else "no chatter (under 10 %)"))
    return worst


MOMENTS = (("dive", .4, "floating at the surface"), ("dive", 1.1, "tips head down wings out"), ("dive", 1.3, "going under"), ("dive", 1.6, "wing fully down"),
           ("dive", 1.9, "next beat"), ("dive", 2.6, "up again gliding"), ("tv", 0, "the empty window"), ("hull", 4.0, "a hull paddling past"),
           ("pass", 3.9, "close pass, rising"), ("pass", 4.3, "wings folded back gliding"), ("turn", 4.0, "gliding in over the floor"), ("turn", 4.5, "curls to turn"))


def _camera_for(what, states):
    k = {"dive": 1.5, "hull": 4.0, "pass": 4.1, "turn": 4.3}[what]
    X = states[min(int(k * 60), len(states) - 1)]["X"][0]
    high = {"dive": -.20, "hull": -.20, "pass": X[1] - .12, "turn": X[1] + .15}[what]      # the film's camera: under the surface, or by the bird
    return Camera(np.array([X[0], high, X[2] + 1.5]), below=.12 if what in ("dive", "hull") else 0.0)


def _label(img, text):
    from PIL import Image, ImageDraw
    im = Image.fromarray(img)
    out = Image.new("RGB", (im.width, im.height + 22), (14, 14, 14))
    out.paste(im, (0, 0))
    ImageDraw.Draw(out).text((4, im.height + 5), text, fill=(225, 225, 225))
    return out


def sheet(tiles, cols, path, title=None, above=None):
    from PIL import Image, ImageDraw
    w, h = tiles[0].size
    rows = (len(tiles) + cols - 1) // cols
    head = 26 if title else 0
    out = Image.new("RGB", (cols * (w + 4), head + rows * (h + 4)), (14, 14, 14))
    if title:
        ImageDraw.Draw(out).text((6, 7), title, fill=(235, 235, 235))
    for k, im in enumerate(tiles):
        out.paste(im, ((k % cols) * (w + 4), head + (k // cols) * (h + 4)))
    if above is not None:
        top = Image.open(above).convert("RGB")
        top = top.resize((out.width, round(top.height * out.width / top.width)))
        both = Image.new("RGB", (out.width, top.height + out.height), (14, 14, 14))
        both.paste(top, (0, 0))
        both.paste(out, (0, top.height))
        out = both
    out.save(path, quality=90)
    print(path)


def judge(path, above=None):
    """Twelve moments of ours, laid out as the film's sheet is: the same order and the same gaps in time."""
    runs, cams, tiles = {}, {}, []
    for what, at, text in MOMENTS:
        if what == "tv":
            win = Windows(640)
            w = Pond(1, 0, win.pool, mind=False, at=[20, 0, -30.0])
            pic = win.picture("south-screen", w.state(), 0.0)[30:238]
        else:
            if what not in runs:
                runs[what] = alone(what, {"dive": 4, "hull": 5, "pass": 5.5, "turn": 5.5}[what])
                cams[what] = _camera_for(what, runs[what])
            s = runs[what]
            for k in range(max(int(at * 60) - 6, 0), int(at * 60) + 1):        # let the camera settle on the bird
                cams[what].pane(s[k]["X"][0])
            pic = cams[what].picture(s[int(at * 60)], at)
        tiles.append(_label(pic, f"{what} {at:.1f} s  {text}"))
    sheet(tiles, 4, path, "Ours: one grey bird, the same moments (the urge fired by hand at second 1; the camera stands 1.5 m off and turns to follow)", above)


def strip(what, path, rate=None, start=None, count=12):
    """A strip of one event as the film's strips were cut: the dive and the hull at 5 a second, the pass and the turn at 8."""
    rate = rate or {"dive": 5, "hull": 5, "pass": 8, "turn": 8}[what]
    start = {"dive": .5, "hull": 2.0, "pass": 3.2, "turn": 3.6}[what] if start is None else start
    s = alone(what, start + count / rate + .2)
    cam = _camera_for(what, s)
    tiles = []
    for j in range(count):
        t = start + j / rate
        for k in range(max(int(t * 60) - 6, 0), int(t * 60) + 1):
            cam.pane(s[k]["X"][0])
        tiles.append(_label(cam.picture(s[int(t * 60)], t), f"{what} {t:.2f} s"))
    sheet(tiles, 4, path, f"Ours: {what}, {rate} frames a second")


# ------------------------------------------------------------------------------------------------------------- the pool's long run, and the clip

FPS = 30


def run(seconds, path, birds=10, seed=3):
    """Step the pool without drawing, keep every bird's state 30 times a second, and say what each TV would have seen."""
    import time
    w = Pond(birds, seed)
    for _ in range(int(20 / w.DT)):                                           # let it settle before the record
        w.step()
    keep, t0, began = [], w.t, time.time()
    for k in range(int(seconds * 120)):
        w.step()
        if k % 4 == 3:
            keep.append(w.state())
    log = {k: np.stack([s[k] for s in keep]) for k in keep[0]}
    ev = [(t - t0, i, what) for t, i, what in w.mind.events if t >= t0]
    np.savez_compressed(path, events=np.array([(t, i) for t, i, _ in ev]), kinds=np.array([e[2] for e in ev]), **log)
    print(f"{seconds} s of {birds} birds in {time.time() - began:.0f} s; {len(ev)} events: " + ", ".join(f"{k} {sum(e[2] == k for e in ev)}" for k in ("dive", "rise", "up", "back", "wall")))
    seen(path)


def seen(path, span=20.0):
    """What each TV saw in a kept run, and the best `span` seconds: one with a bird near the glass and one further off, on both TVs if it can."""
    log = np.load(path)
    X = log["X"]
    _, tvs, a = layout()
    n = len(X)
    near, mid, any_ = np.zeros((2, n)), np.zeros((2, n)), np.zeros((2, n))
    for j, name in enumerate(("south-screen", "north-screen")):
        g = Glass(tvs[name], a)
        V, ok = g.seen(X.reshape(-1, 3))
        o = V - g.eye
        on = (o[:, :2] / o[:, 2:3] * -g.eye[2] + g.eye[:2] - g.rc)            # where on the TV, from the ring's middle
        ok &= np.linalg.norm(on, axis=1) < a.ring / 2 - .06
        far = np.linalg.norm(X.reshape(-1, 3) - np.array([g.gc[0], g.gc[1], -a.deep]), axis=1)
        ok, far = ok.reshape(n, -1), far.reshape(n, -1)
        near[j], mid[j], any_[j] = (ok & (far < 1.5)).any(1), (ok & (far >= 1.5) & (far < 4.0)).any(1), ok.any(1)
        print(f"{name}: some bird in the glass {any_[j].mean():.0%} of the time; one within 1.5 m {near[j].mean():.1%}; one 1.5 to 4 m off {mid[j].mean():.1%}")
    f = int(span * FPS)
    c = lambda q: np.concatenate([[0], np.cumsum(q)])
    win = lambda q: (c(q)[f:] - c(q)[:-f]) / f
    score = (np.minimum(win(near.max(0)), .15) * 4 + np.minimum(win(mid.max(0)), .4) + .3 * np.minimum(win(any_[0]), .5) + .3 * np.minimum(win(any_[1]), .5)
             + .5 * np.minimum(win(near[0]), .05) * 4 + .5 * np.minimum(win(near[1]), .05) * 4)
    best = np.argsort(-score)
    picked = []
    for k in best:
        if all(abs(k - q) > f for q in picked):
            picked.append(int(k))
        if len(picked) == 4:
            break
    for k in picked:
        s = slice(k, k + f)
        print(f"  from {k / FPS:6.1f} s: near {near[0][s].mean():.0%} / {near[1][s].mean():.0%}, further off {mid[0][s].mean():.0%} / {mid[1][s].mean():.0%}, "
              f"any {any_[0][s].mean():.0%} / {any_[1][s].mean():.0%} (left / right)")
    return picked


def at(log, k):
    return {name: log[name][k] for name in ("X", "R") + Birds.POSE}


def stills(path, out, seconds, width=480):
    log, win = np.load(path), Windows(width)
    tiles = [_label(win.both(at(log, int(float(t) * FPS)), float(t)), f"{float(t):.2f} s   left TV | right TV") for t in seconds]
    sheet(tiles, 2 if len(tiles) > 1 else 1, out)


def clip(path, start, out, seconds=20.0, width=960):
    log, win = np.load(path), Windows(width)
    film = win.F.Film(out, (2 * width, width * 9 // 16), FPS)
    for k in range(int(start * FPS), int((start + seconds) * FPS)):
        film.add(np.ascontiguousarray(win.both(at(log, k), k / FPS)))
    film.close()
    print(out)


if __name__ == "__main__":
    a = sys.argv[1:]
    if not a:
        raise SystemExit(__doc__)
    if a[0] == "check":
        check()
    elif a[0] == "chatter":
        chatter()
    elif a[0] == "judge":
        judge(a[1], a[2] if len(a) > 2 else None)
    elif a[0] == "strip":
        strip(a[1], a[2], *(float(x) for x in a[3:5]))
    elif a[0] == "run":
        run(float(a[1]), a[2], *(int(x) for x in a[3:5]))
    elif a[0] == "seen":
        seen(a[1])
    elif a[0] == "stills":
        stills(a[1], a[2], a[3:])
    elif a[0] == "clip":
        clip(a[1], float(a[2]), a[3], *(float(x) for x in a[4:5]))
    else:
        raise SystemExit(__doc__)
