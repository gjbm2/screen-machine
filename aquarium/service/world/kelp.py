"""The kelp forest: the world of the scene `kelp`. Sixty blacksmith in a loose shoal facing the current, surfperch, senoritas and blue rockfish beside the
plants, three garibaldi on their patches of rock, two gopher rockfish that lie on it, a leopard shark and a harbour seal whose ranges are far wider than the
windows. Every number is in aquarium/scene/kelp.json; the film, the counts and what is still wrong: aquarium/handover/wip/kelp/world.md.

It stands on the platform's shared parts (docs/AQUARIUM_PLATFORM.md): fins.py for all the bodies (one swim.Pieces and one swim.Swim hold the hundred and one:
nothing sets a place or a speed), life.py for the urges and the look round, solids.py for the rock, the stems and the touch, flow.py for the swell, the tide
and the eddies. Here is only what is this scene's own:

  geometry(), sea_floor(), stems()   the set: a ledge, its boulders, the plants' holdfasts, and every plant's stem, which goes with the swell;
  beside(), patches(), perches()     places: beside a plant's column of blades; over the rock round a garibaldi's boulder; on a boulder's top;
  Keep, Pick, Post, Lie, Glide, Travel, Surface   the habits the common ones do not have: a place in a drifting shoal; a dart at a speck and back; a hang that goes on
                                     after a dart; a rest that takes hold of the rock; a way made with a few beats and a glide; a journey between far places; the seal's breath;
  _swimmers()                        the shark and the seal have no fins that row: they go where their nose goes, and never ask to turn far off it at once;
  the swell's pressure               on every piece of every body: a fish at rest goes to and fro with the water, as the film's do.

The plants are not animals and are not on the wire: the SURGE block carries the first swell train and the tide, and their material sways by it.

What it sends for each animal (aquarium/service/protocol.py REC; fins.md has the law of the side fin):
  p, q          where its frame is, a share `pivot` of its length behind its snout (the beat's swing is in it), and its axes;
  phase, amp    the tail's beat in turns; its strength, 0 a glide .. 1 the kind's most;
  bend          the spine's steady bend, -1..1 of the kind's most (`does.bend_most`), + to the right;
  pect, pamp    the side fins' stroke in turns; their effort 0..1;
  k[0], k[1], k[2]   the left and the right fin's push forward, and half of both fins' push upward, -1..1;
  x[0], x[1]    half of (left fin up less right fin up); the brake (side fins spread face on), 0..1.
The shark and the seal hold their paired fins still: pect, pamp, k and x of theirs mean nothing and are 0.
"""
from __future__ import annotations

import json
import math

import numpy as np

from aquarium.service.world import base
from aquarium.service.world import fins as FN
from aquarium.service.world import flow
from aquarium.service.world import life as LF
from aquarium.service.world import solids as SO

VIEW = "kelp"
EVENTS = base.events(VIEW)
SCENE = base.SCENES / f"{VIEW}.json"
SUBSTEPS = 1                  # 60 a second: fins.md asks for 120. Measured here (world.md): its reflexes chatter no more at 60, and a step costs half
STIFF = 80.0                  # radians a second: how hard rock is. solids.py's own 120 needs shorter steps than these
GIVE = 0.03                   # metres: so the glass begins this far behind the picture, by which a fast snout may press into it
BOULDER, HOLDFAST, LEDGE = 0, 1, 2          # `what` a solid is
NEAR = 7.0                    # metres behind the glass: a plant nearer than this is a stem of FINE pieces, one further of COARSE
FINE, COARSE = 4, 2


def load(scene=None) -> dict:
    return base.read(VIEW) if scene is None else scene if isinstance(scene, dict) else json.loads(open(scene).read())


# ---------------------------------------------------------------------------------------------------------------- the set

def geometry(scene: dict) -> dict:
    """The set as arrays. balls: x, y, z, radius, half height over radius, as the rock is drawn (the boulders first, in the scene's order, then every plant's holdfast). cols: every
    plant's x, z, foot, top, radius of its column of blades, lean of its top (tall plants, young plants, the near frond)."""
    w, s = scene["water"], scene["set"]
    lg, col = s["ledge"], s["column"]
    top = lambda d: lg["top"] + lg["rise"] * d                                            # noqa: E731
    form = s["boulder_form"]
    balls = [[x, top(d) + r * (1 - 2 * sunk), -d, r * form[k % len(form)][0], form[k % len(form)][1] / form[k % len(form)][0]] for k, (x, d, r, sunk) in enumerate(s["boulders"])]
    cols = []
    for x, d, r, lean in s["tall"]:
        cols.append([x, -d, w["bed"], w["surface"], r, lean])
        balls.append([x, w["bed"] + .04, -d, col["holdfast"][0], 1.0])
    for x, d, r, lean in s["young"] + [s["frond"]]:
        cols.append([x, -d, top(d), w["surface"], r, lean])
        balls.append([x, top(d) + .04, -d, col["holdfast"][1], 1.0])
    return {"ledge": np.array([lg["top"], lg["rise"], lg["edge_x"], lg["edge_run"]], float), "balls": np.array(balls, float), "cols": np.array(cols, float),
            "table": np.array(col["sway"], float), "stem": float(col["stem"]), "late_s": float(col["late_s"]), "boulders": len(s["boulders"]), "column": col,
            "tall": len(s["tall"]), "bed": float(w["bed"]), "top": float(w["surface"])}


def sea_floor(geo: dict, x, z):
    """The rock under a place: the ledge's top, or the forest's bed."""
    lg = geo["ledge"]
    return np.where(np.asarray(x) > lg[2] + lg[3] * np.asarray(z), lg[0] - lg[1] * np.asarray(z), geo["bed"])


def share(geo: dict, y):
    """(plants, heights) how high up each plant a height is, 0..1, and the share of the water's travel that the plant has there."""
    c = geo["cols"]
    f = np.clip((np.asarray(y, float) - c[:, 2:3]) / np.maximum(c[:, 3:4] - c[:, 2:3], 1e-6), 0, 1)
    return f, np.interp(f, geo["table"][:, 0], geo["table"][:, 1])


def axis(geo: dict, y, moved):
    """Where each plant's bundle of stems is at the heights y (plants, k), the surface's water having gone `moved` (plants, 3): (plants, k, 3)."""
    c = geo["cols"]
    f, s = share(geo, y)
    return np.stack([c[:, 0:1] + c[:, 5:6] * np.minimum(1, 1.6 * f) ** 1.5 + s * moved[:, 0:1], np.broadcast_to(y, f.shape), c[:, 1:2] + s * moved[:, 2:3]], 2)


# ---------------------------------------------------------------------------------------------------------------- how a frond moves
# The owner, 27 Dec: "the kelp all moves in perfect unrealistic sync". Every frond of a plant went as one rigid piece by the water at the plant's top,
# and the swell is 34 and 53 m long, so the plants of a TV were within a second of each other. Now each frond answers the water by its own make, and
# the water has slow surges that roll through the forest under the swell (kelp.json set.column: surge, frond, flutter, and frond_from for the films).
# One rule, three readers: Stems here (the plant's middle: no seed), kelp_engine.move (every vertex, beside the shader), Shaders/kelp_plant_move.hlsl.

HASH = (0.6180340, 0.7548777, 0.5698403, 0.4142136, 0.3247180, 0.2207441)     # a frond's six numbers: frac(seed * HASH[i]), the same text in the shader


def whole(w):
    """The nearest angular frequency that goes a whole number of times into the plug-in's 3000 s clock (the shader draws it from that clock: no jump)."""
    return 2 * np.pi * np.maximum(np.floor(np.asarray(w, float) * flow.LOOP_S / (2 * np.pi) + 0.5), 1) / flow.LOOP_S


def carried(F, P, t, k=0):
    """How far the swell has carried the water from its place of rest, sideways only: flow's own trains, each point at its own clock t (n,)."""
    P, t = np.asarray(P, float), np.asarray(t, float)
    H = F.top[k] - F.bed[k]
    h = np.clip(P[:, 1] - F.bed[k], 0, H)
    out = np.zeros_like(P)
    for a, om, kx, kz, ph in F.swell[k]:
        if a == 0.0:
            continue
        q = math.hypot(kx, kz)
        s = a * np.cosh(q * h) / math.cosh(q * H) * np.sin(kx * P[:, 0] + kz * P[:, 2] - om * t + ph)
        out[:, 0] -= s * kx / q
        out[:, 2] -= s * kz / q
    return out


def surge_rows(rows) -> np.ndarray:
    """kelp.json's surge (half travel m, period s, length m, heading degrees, phase) as (a, w, kx, kz, phase), w whole in the plug-in's clock."""
    out = []
    for a, period, length, heading, phase in rows or []:
        q, h = 2 * np.pi / length, np.radians(heading)
        out.append([a, float(whole(2 * np.pi / period)), q * np.cos(h), -q * np.sin(h), phase])
    return np.array(out, float).reshape(-1, 5)


def surge(rows, P, t):
    """The slow surges' travel at each place, sideways, the same at every depth: plants a few metres apart are seconds apart in them."""
    P, t = np.asarray(P, float), np.asarray(t, float)
    out = np.zeros_like(P)
    for a, w, kx, kz, ph in rows:
        q = math.hypot(kx, kz)
        s = a * np.sin(kx * P[:, 0] + kz * P[:, 2] - w * t + ph)
        out[:, 0] -= s * kx / q
        out[:, 2] -= s * kz / q
    return out


def make(col: dict, L, w1: float, seed=None) -> dict:
    """Each frond's own make from its seed (0..255; None: the plants' middle, as Stems has it) and its length L (m). w1: the first swell's
    angular frequency: a first-order lag of `late` s goes 1 / sqrt(1 + (w1 late)^2) as far, here as a share of the plants' middle."""
    fr = col["frond"]
    L = np.asarray(L, float)
    Lr = np.sqrt(np.maximum(L, 0.3) / fr["length_m"])
    if seed is None:
        h = [np.full(L.shape, .5) for _ in HASH]
    else:
        h = [np.mod(np.asarray(seed, float) * c, 1.0) for c in HASH]
    (l0, l1), (s0, s1) = fr["lift"], fr["stiff"]
    lift, stiff = l0 + (l1 - l0) * h[0], s0 + (s1 - s0) * h[1]
    mid = fr["late_s"] * Lr
    late = mid * stiff / lift
    w0 = whole(2 * np.pi / (fr["own_period_s"] * Lr / np.sqrt(lift)))
    return {"late": late, "gain": np.sqrt((1 + (w1 * mid) ** 2) / (1 + (w1 * late) ** 2)), "limp": fr["limp"] * (stiff - s0) / (s1 - s0),
            "own": 0.0 if seed is None else fr["own_m"] * Lr * (0.6 + 0.8 * h[3]), "w0": w0, "w2": 2 * np.pi * np.floor(1.31 * np.round(w0 * flow.LOOP_S / (2 * np.pi)) + 0.005) / flow.LOOP_S, "wm": whole(w0 / 4.3),
            "turn": 2 * np.pi * h[4], "ph": 2 * np.pi * h[2], "phm": 2 * np.pi * h[5]}


def blade_w(fl: dict, b):
    """A blade's flutter, radians a second: a whole number of cycles in the plug-in's clock between hz[0] and hz[1], picked from its seed (512ths) in
    exact steps (k scrambled by 197 mod 512), so that 32 and 64 bits pick the same."""
    k = np.floor(np.asarray(b, float) * 512 + 0.5)
    k2 = k * 197 - 512 * np.floor(k * 197 / 512)
    n0, nr = np.floor(fl["hz"][0] * flow.LOOP_S + 0.5), np.floor((fl["hz"][1] - fl["hz"][0]) * flow.LOOP_S + 0.5)
    return 2 * np.pi * (n0 + np.floor(k2 / 512 * nr + 0.001)) / flow.LOOP_S


def frond_move(water, col, P, place, foot, top, L, t, seed=None, blade=None, S=0.0, surface=None):
    """Where the swell and the surges have moved points of fronds from their calm places P (n, 3, world m), each of a plant standing at `place`
    (n, 2: x, z) from `foot` to `top` (n,: heights), on a frond L long (n,) with its seed (n,; None: the plant's middle), S metres out along a blade
    tied there (n,; 0 on a stem) with the blade's own seed (n,, 0..1), at the water's clock t: (n, 3) metres.
    The frond follows the water late by its make, its top later than its foot (it bends along its length), the canopy at the surface later and
    less far; its own sway at its own period rides on that; a blade follows its stem later the further out it is, and flutters at its own rate,
    more when the water streams past it."""
    P = np.asarray(P, float)
    n = len(P)
    S = np.broadcast_to(np.asarray(S, float), (n,))
    F = water.F
    fr, fl = col["frond"], col["flutter"]
    surface = float(F.top[0]) if surface is None else surface
    mk = make(col, L, float(F.swell[0, 0, 1]) if F.swell.shape[1] else 1.0, seed)
    tb = np.asarray(col["sway"], float)
    f = np.clip((P[:, 1] - foot) / np.maximum(top - foot, 1e-3), 0, 1)
    g = np.interp(f, tb[:, 0], tb[:, 1])
    g = g + mk["limp"] * (tb[-1, 1] * f - g)
    lo, hi = surface - fr["canopy_m"][0], surface - fr["canopy_m"][1]
    c = np.clip((P[:, 1] - lo) / (hi - lo), 0, 1)
    c = c * c * (3 - 2 * c)
    stem_t = t - col["late_s"] - mk["late"] * (1 - fr["up_share"] + fr["up_share"] * f) - fr["canopy_late_s"] * c
    tw = stem_t - col["trail_s"] * S
    tops = np.stack([place[:, 0], top, place[:, 1]], 1)
    rows = surge_rows(col.get("surge"))
    hold = (1 - fr["canopy_hold"] * c) * g * mk["gain"]
    out = (carried(F, tops, tw) + surge(rows, P, tw)) * hold[:, None]
    if seed is not None:
        env = 0.55 + 0.45 * np.sin(mk["wm"] * tw + mk["phm"])
        a = mk["own"] * env * f ** 1.6 * (1 - fr["canopy_hold"] * c)
        s1, s2 = np.sin(mk["w0"] * tw + mk["ph"]), 0.5 * np.sin(mk["w2"] * tw + 2 * mk["ph"])
        ct, st = np.cos(mk["turn"]), np.sin(mk["turn"])
        out[:, 0] += a * (ct * s1 - st * s2)
        out[:, 2] += a * (st * s1 + ct * s2)
    if blade is not None:
        past = np.linalg.norm((carried(F, tops, stem_t) - carried(F, tops, tw))[:, [0, 2]], axis=1)
        speed = past / np.maximum(col["trail_s"] * S, 1e-3)
        reach = np.minimum(S / fl["reach_m"], 1.0) ** 1.5
        amp = fl["m"] * reach * (fl["still"] + (1 - fl["still"]) * np.minimum(speed / fl["speed"], 1.5))
        b = np.asarray(blade, float)
        wave = amp * np.sin(blade_w(fl, b) * t - 2 * np.pi * S / fl["wave_m"] + 2 * np.pi * b)
        rx, rz = P[:, 0] - place[:, 0], P[:, 2] - place[:, 1]
        r = np.maximum(np.hypot(rx, rz), 1e-4)
        d = np.stack([-rz / r * 0.5, np.ones(n), rx / r * 0.5], 1) / math.sqrt(1.25)
        out += np.where(S[:, None] > 0, wave[:, None] * d, 0.0)
    return out


class Stems:
    """Every plant's stem as a chain of capsules that go with the swell and the surges, as the plant's middle frond does (frond_move)."""

    def __init__(self, geo: dict, S):
        self.geo, self.S = geo, S
        c = geo["cols"]
        self.of, self.lo, self.hi = [], [], []
        for k in range(len(c)):
            n = FINE if c[k, 1] > -NEAR else COARSE
            ys = c[k, 2] + (c[k, 3] - c[k, 2]) * np.linspace(0, 1, n + 1) ** .8
            for a, b in zip(ys[:-1], ys[1:]):
                self.of.append(k), self.lo.append(a), self.hi.append(b)
        self.of, self.lo, self.hi = np.array(self.of), np.array(self.lo), np.array(self.hi)
        S.m_r[:], S.m_room[:] = geo["stem"], 0
        self.tops = np.stack([c[:, 0], c[:, 3], c[:, 1]], 1)
        f = lambda y: np.clip((y - c[self.of, 2]) / (c[self.of, 3] - c[self.of, 2]), 0, 1)                   # noqa: E731
        self.at = [np.stack([c[self.of, 0] + c[self.of, 5] * np.minimum(1, 1.6 * f(y)) ** 1.5, y, c[self.of, 1]], 1) for y in (self.lo, self.hi)]
        self.moved = np.zeros((len(c), 3))

    @staticmethod
    def count(geo: dict) -> int:
        return int(np.where(geo["cols"][:, 1] > -NEAR, FINE, COARSE).sum())

    def set(self, water: flow.Flow, t: float) -> None:
        a, b, top = self._move(water, t)
        a0, b0, _ = self._move(water, t - self.DT)
        self.moved = top
        self.S.m_a[:] = self.at[0] + a
        self.S.m_b[:] = self.at[1] + b
        self.S.m_v[:] = .5 * ((a - a0) + (b - b0)) / self.DT

    DT = 0.05                   # s: the stems' speed, from where they were this long before

    def _move(self, water, t):
        """The capsules' ends moved as the plant's middle frond (frond_move with no seed), and the water's travel at each plant's top (`moved`)."""
        c, col, k = self.geo["cols"], self.geo["column"], len(self.of)
        P = np.concatenate([self.at[0], self.at[1], self.tops])
        own = np.concatenate([self.of, self.of, np.arange(len(c))])
        m = frond_move(water, col, P, c[own][:, [0, 1]], c[own, 2], c[own, 3], c[own, 3] - c[own, 2], t)
        return m[:k], m[k:2 * k], m[2 * k:] / float(self.geo["table"][-1, 1])


def solid_set(scene: dict, geo: dict):
    """The water's box, the ledge as one block that lies as its edge runs, the boulders and the holdfasts."""
    rg, (top, rise, edge, run) = scene["range"], geo["ledge"]
    along = np.array([run, -rise, 1.0])
    along /= np.linalg.norm(along)
    up = np.array([0.0, 1.0, rise])
    up /= np.linalg.norm(up)
    into = np.cross(up, along)
    into *= np.sign(into[0])
    z = -20.0
    corner = np.array([edge + run * z, top - rise * z, z])
    half = np.array([45.0, 4.0, 60.0])
    ledge = {"form": "block", "at": tuple(corner + into * half[0] - up * half[1]), "half": tuple(half), "turn": np.stack([into, up, np.cross(into, up)], 1), "what": LEDGE}
    balls = [{"form": "ellipsoid", "at": tuple(b[:3]), "half": (b[3], b[3] * b[4], b[3]), "what": BOULDER if k < geo["boulders"] else HOLDFAST} for k, b in enumerate(geo["balls"])]
    S = SO.make(rooms=[{"box": (*rg["x"], geo["bed"], geo["top"], rg["z"][0], -GIVE)}], solids=[ledge, *balls], moving=Stems.count(geo))
    return S


# ---------------------------------------------------------------------------------------------------------------- places

def beside(geo: dict, S, rng, u: dict, room: float, per=70) -> LF.Places:
    """Places beside the plants near the house (`plants_m`): at some share of the plant's height, `off` metres outside its column of blades."""
    out = []
    for k, c in enumerate(geo["cols"]):
        if -c[1] > u["plants_m"]:
            continue
        f = rng.uniform(*(u["height_tall"] if k < geo["tall"] else u["height"]), per)
        a, r = rng.uniform(0, 2 * np.pi, per), c[4] + rng.uniform(*u["off"], per) + room
        out.append(np.stack([c[0] + c[5] * np.minimum(1, 1.6 * f) ** 1.5 + r * np.cos(a), c[2] + f * (c[3] - c[2]), c[1] + r * np.sin(a)], 1))
    P = np.concatenate(out)
    ok = (P[:, 2] < -.35 - room) & (P[:, 1] < geo["top"] - room - .15) & (SO.nearest_many(np.ascontiguousarray(P), np.zeros(len(P), np.int64), S)[0] > room + .08)
    return LF.Places(P[ok])


def patches(geo: dict, S, rng, homes, radius: float, above, room: float, per=150) -> LF.Places:
    """Places over the rock round these boulders: a garibaldi's ground."""
    a, d = rng.uniform(0, 2 * np.pi, (len(homes), per)), radius * np.sqrt(rng.uniform(.05, 1, (len(homes), per)))
    b = geo["balls"][homes]
    x, z = (b[:, 0:1] + d * np.cos(a)).ravel(), (b[:, 2:3] + d * np.sin(a)).ravel()
    lg = geo["ledge"]
    P = np.stack([x, sea_floor(geo, x, z) + room + rng.uniform(*above, len(x)), z], 1)
    ok = (x > lg[2] + lg[3] * z + .2) & (z < -.4) & (SO.nearest_many(np.ascontiguousarray(P), np.zeros(len(P), np.int64), S)[0] > .8 * room)
    return LF.Places(P[ok])


# ---------------------------------------------------------------------------------------------------------------- this scene's own habits

class Life(LF.Life):
    """life.Life in a swell. `ride`: how far the swell has carried the water that each is in. The shared `stay_here` takes the place where the animal is just
    now for its place in still water, and `step` then adds the ride a second time: it would swim off by as much as the swell. Here the ride is taken off."""
    ride = None

    def stay_here(self, i, tilt=0.0):
        super().stay_here(i, tilt)
        if self.ride is not None:
            self.spot[i] -= self.ride[i]


class Keep(LF.Habit):
    """Its own place in a shoal, which drifts (World._shoal): it hangs there facing the current, and swims back when it has been carried off."""

    def begin(self, life, i, u):
        life.go_to(i, life.world.base[i])
        return True

    def go(self, life, i, u, dt):
        life.spot[i] = life.world.base[i]
        life.face[i] = life.world.heading[i] if life.there(i) else LF.NONE
        return True


class Pick(LF.Habit):
    """A dart at a speck or a blade a length or two off; then whatever it was at takes it back."""
    numbers = {"reach_bl": [.7, 2.0], "for_s": .7, "pace": 2.0}

    def begin(self, life, i, u):
        way = life.rng.normal(0, 1, 3) * [1, .6, 1]
        p = life.X[i] + way / max(np.linalg.norm(way), 1e-6) * life.draw(u["reach_bl"]) * life.L[i]
        if life.room_at(i, p[None])[0] < max(life.wide[i], life.high[i]) + .03:
            return False
        life.mem[i]["until"] = life.t + u["for_s"]
        life.go_to(i, p - (life.ride[i] if life.ride is not None else 0), u["pace"], slack=.4)
        return True

    def go(self, life, i, u, dt):
        return life.t < life.mem[i]["until"]


class Post(LF.Hang):
    """life.py's hang; but a dart at a speck does not end it: it goes back to where it hung, until its time there is up."""

    def begin(self, life, i, u):
        w = life.world
        if life.t < w.until[i]:
            life.mem[i]["tilt"] = 0.0
            life.go_to(i, w.post[i], u["pace"])
            return True
        return super().begin(life, i, u)

    def go(self, life, i, u, dt):
        m, w = life.mem[i], life.world
        still = super().go(life, i, u, dt)
        if "until" in m and "told" not in m:                                 # it has come to rest there
            m["told"] = True
            if life.t < w.until[i]:
                m["until"] = w.until[i]
            w.until[i] = m["until"]
        if "told" in m:
            w.until[i], w.post[i] = m["until"], life.spot[i]
        return still


class Lie(LF.Rest):
    """life.py's rest on a rock; but it closes its fins only once it has hold of the rock, and when the swell has washed it off it swims back."""

    def go(self, life, i, u, dt):
        m, w = life.mem[i], life.world
        still = super().go(life, i, u, dt)
        if "until" in m:
            if w.felt.now[i, SO.BED:SO.ANIMAL].any():
                m["held"] = life.t + 1.0
            holds = life.t < m.get("held", 0.0)
            life.folded[i] = life.still[i] = holds
            life.avoid[i] = 0.0
            life.spot[i] = m["p"] if holds else m["p"] - [0, .6 * life.high[i], 0]
        return still


class Glide(Post):
    """The same; but the way there is a few beats of the tail, then a glide until it is slow (the film's dark fish)."""
    numbers = {**LF.Hang.numbers, "beats": [3, 5], "burst": 1.3, "glide_s": [2.0, 4.5], "glide": .4}

    def go(self, life, i, u, dt):
        m = life.mem[i]
        if "until" not in m and not life.there(i):
            far = float(np.linalg.norm(life.spot[i] - life.X[i]))
            if far < 2.0 * life.L[i]:
                life.coast[i], life.go[i] = False, u["pace"] * life.pace[i]
            else:
                beats(life, i, u, u["pace"] * life.pace[i], u["burst"])
        else:
            life.coast[i] = False
        return super().go(life, i, u, dt)

    def stop(self, life, i, u):
        life.coast[i] = False


def beats(life, i, u, pace, burst) -> None:
    """Some beats of the tail above its pace, then it lets itself glide, and again."""
    m = life.mem[i]
    if life.t >= m.get("gait", 0.0):
        life.coast[i] = "gait" in m and not life.coast[i]                    # it sets off with its tail
        m["gait"] = life.t + (life.draw(u["glide_s"]) if life.coast[i] else float(life.rng.uniform(*u["beats"])) / life.tail_hz[i])
    life.go[i] = pace * (u["glide"] if life.coast[i] else burst)


class Travel(LF.Habit):
    """From far place to far place, through a range much wider than the windows (`range.lanes`: x, y, z, how readily, 1 by the house)."""

    def begin(self, life, i, u):
        self.next(life, i, u)
        return True

    def next(self, life, i, u, house=False):
        w, r = life.world, life.rows[life.kind[i]]["range"]
        lanes, X = w.lanes[life.kind[i]], life.X[i]
        way = lanes[:, :3] - X
        d, f = np.linalg.norm(way, axis=1), life.fwd[i]
        ang = np.degrees(np.arccos(np.clip((way[:, [0, 2]] @ f[[0, 2]]) / np.maximum(np.hypot(way[:, 0], way[:, 2]) * max(np.hypot(f[0], f[2]), 1e-6), 1e-6), -1, 1)))
        far = d >= r["hop_m"][0]
        ok = (lanes[:, 4] > 0) & (d >= 3.0) if house else far & (d <= r["hop_m"][1])
        clear = np.array([w.open_way(X, p, .5 * life.clear[i] + life.high[i]) for p in lanes[:, :3]])       # it does not set off into the rock
        ok = ok & clear if (ok & clear).any() else far & clear if (far & clear).any() else far
        p = np.where(ok, lanes[:, 3] / (1 + (ang / r["ahead_deg"]) ** 4), 0.0)
        to = int(life.rng.choice(len(lanes), p=p / p.sum()))
        w.leg[i] = life.draw(r["go"]) / life.pace[i]
        life.mem[i]["to"] = to
        life.go_to(i, lanes[to, :3], w.leg[i])
        if lanes[to, 4] > 0:
            life.note("passes", i, loud=True)

    def go(self, life, i, u, dt):
        m, r = life.mem[i], life.rows[life.kind[i]]["range"]
        if life.world.called[i]:                                             # an event: by the house next
            life.world.called[i] = False
            self.next(life, i, u, house=True)
        elif np.linalg.norm(life.spot[i] - life.X[i]) < r["arrive_m"] or life.blocked[i] > 6.0:
            self.next(life, i, u)
        if "beats" in u:
            beats(life, i, u, life.world.leg[i] * life.pace[i], 1.15)
        return True

    def stop(self, life, i, u):
        life.coast[i] = False


class Surface(LF.Habit):
    """The seal's breath: up on a slant to the surface ahead of it, there for a while with its nostrils out, and down again."""
    numbers = {"for_s": [18, 40], "under": .22, "most_s": 60.0}

    def begin(self, life, i, u):
        f, x0, x1 = life.fwd[i], life.box[0, 0], life.box[0, 1]
        life.go_to(i, [min(max(life.X[i, 0] + 3 * f[0], x0 + 3), x1 - 3), life.box[0, 3] - u["under"] - life.high[i], min(life.X[i, 2] + 3 * f[2], -3.0)], life.world.leg[i])
        life.slack[i] = .6
        life.note("goes up", i)
        return True

    def go(self, life, i, u, dt):
        m = life.mem[i]
        if "until" not in m:
            if life.there(i):
                m["until"] = life.t + life.draw(u["for_s"])
                life.stay_here(i)
                life.slack[i], life.still[i] = 1.5, True
                life.note("breathes", i, loud=True)
            return life.t - life.left[i] < u["most_s"]
        return life.t < m["until"]


HABITS = {"keep": Keep(), "pick": Pick(), "post": Post(), "glide": Glide(), "lie": Lie(), "travel": Travel(), "seal.breathe": Surface()}
EVENT_URGE = {"move": "hang", "patrol": "patrol", "breathe": "breathe", "shift": "shift"}      # what an event's word is among a kind's urges


# ---------------------------------------------------------------------------------------------------------------- the cast and the world

class Cast(base.Cast):
    view = VIEW


class World(base.World):
    Cast = Cast

    def build(self):
        sc, c = self.scene, self.cast
        self.L, self.kind = c.length, c.kind
        self.names = [s["name"] for s in c.species]
        self.geo = g = geometry(sc)
        self.S = solid_set(sc, g)
        self.water = flow.Flow(sc["water"], self.seed)
        self.stems = Stems(g, self.S)
        self.stems.set(self.water, 0.0)
        n, rng = c.n, np.random.default_rng([self.seed, 31])
        # ---- the places
        row = c.by_name
        high = lambda s: float(np.max(np.asarray(s["body"]["outline"])[:, 1:4])) * max(s["length_range"])                  # noqa: E731
        near = SO.nearest_many
        P = rng.uniform([-9, -.8, -10], [9, 1.7, -.5], (5000, 3))
        places = {"open": LF.Places(P[near(P, np.zeros(len(P), np.int64), self.S)[0] > .15][:2200])}
        for s in c.species:
            if "beside" in s:
                places[f"beside {s['name']}"] = beside(g, self.S, rng, s["beside"], .5 * high(s))
        gb = row["garibaldi"]
        balls = g["balls"]
        places["homes"] = LF.Places(balls[gb["patch"]["homes"], :3])
        places["patch"] = patches(g, self.S, rng, gb["patch"]["homes"], gb["ground"]["radius_m"], gb["patch"]["above"], .7 * high(gb))
        tops = balls[:g["boulders"], :3] + [0, 1, 0] * balls[:g["boulders"], 3:4] * balls[:g["boulders"], 4:5]
        tops = tops[(tops[:, 1] < g["top"] - .6) & (tops[:, 2] < -1.0)]
        places["perches"] = LF.Places(tops, np.tile([0.0, 1.0, 0.0], (len(tops), 1)))
        rows = [{**s, "urges": {k: {**u, "at": f"beside {s['name']}"} if u.get("at") == "beside" else u for k, u in s["urges"].items()}} for s in c.species]
        # ---- the minds
        self.life = lf = Life(rows, self.L, self.S, seed=self.seed, places=places, night=self.night, habits=HABITS)
        lf.world, lf.coast = self, np.zeros(n, bool)
        lf.tail_hz = np.array([s["body"]["does"]["cruise"] / s["body"]["does"]["stride"] for s in c.species])[self.kind]
        self.base, self.heading, self.leg, self.called = np.zeros((n, 3)), np.zeros(n), np.ones(n), np.zeros(n, bool)
        self.post, self.until = np.zeros((n, 3)), np.zeros(n)                       # where each hangs beside its plant, and until when
        tide = sc["water"]["tide"]
        self.upstream = math.atan2(-tide[0], tide[1])                                # the heading that faces the tide
        self.shoals = {k: self._begin_shoal(s, lf.who[k], rng) for k, s in enumerate(c.species) if "shoal" in s}
        self.lanes = {k: self._lanes(s) for k, s in enumerate(c.species) if "range" in s}
        self.big = np.array([i for k in self.lanes for i in lf.who[k]], int)
        self.rests = np.array(["perches" == next(iter(s["urges"].values())).get("at") for s in c.species])[self.kind]       # these lie on the rock: the swell does not carry their place
        X, yaw = self._deal(rng)
        lf.begin(X, yaw)
        # ---- the bodies
        self.b = b = FN.Bodies(c.species, self.L, X, yaw, self.seed)
        self.felt = SO.Touch(b.p, 0, b.half, b.tall, stiff=STIFF)
        self.steep = np.array([s["body"]["does"]["steep"] for s in c.species])[self.kind]
        self.least = np.array([s["keeps"].get("least_bl", 0.0) for s in c.species])[self.kind] * self.L
        self._night = self.night
        if len(self.big):                                                           # these are under way
            xi = np.zeros((n, 3))
            xi[self.big] = -b.R[self.big, :, 2] * lf.pace[self.big, None]
            b.swim.start(xi)

    # ------------------------------------------------------------------------------------------------ where they begin

    def _deal(self, rng):
        lf, X, yaw = self.life, np.zeros((self.cast.n, 3)), rng.uniform(-np.pi, np.pi, self.cast.n)
        taken: list = []
        for k, s in enumerate(self.cast.species):
            who = lf.who[k]
            for m, i in enumerate(who):
                if k in self.shoals:
                    p = self.base[i]
                    yaw[i] = self.heading[i]
                elif k in self.lanes:
                    ln = self.lanes[k]
                    far = np.flatnonzero(ln[:, 4] == 0)
                    p = ln[rng.choice(far), :3]
                    yaw[i] = math.atan2(-p[0], p[2] + 9.0)                          # towards the middle of its range
                else:
                    at = "homes" if s.get("ground") else next(iter(lf.rows[k]["urges"].values()))["at"]
                    P = lf.places["patch"] if s.get("ground") else lf.places[at]
                    ok = np.ones(len(P.at), bool)
                    if lf.ground[i]:
                        ok = np.hypot(*(P.at - lf.ground[i][0])[:, [0, 2]].T) < lf.ground[i][1]
                    if taken:
                        d = np.min(np.linalg.norm(P.at[:, None] - np.array(taken)[None], axis=2), 1)
                        ok &= d > min(.35, .9 * d[ok].max())
                    q = rng.choice(np.flatnonzero(ok))
                    p = P.at[q] + P.out[q] * lf.high[i]
                X[i] = p
                taken.append(p)
        return X, yaw

    def _lanes(self, s):
        """A place in the rock is no place: the water over it that its belly is easy in."""
        lanes, lf = np.array(s["range"]["lanes"], float), self.life
        i = lf.who[self.names.index(s["name"])]
        if len(i):
            low = sea_floor(self.geo, lanes[:, 0], lanes[:, 2]) + .08 + .3 * self.L[i].max() + lf.high[i].max() + .15
            lanes[:, 1] = np.minimum(np.maximum(lanes[:, 1], low), self.geo["top"] - .4)
        return lanes

    def open_way(self, a, b, room: float) -> bool:
        """Is there water over the rock, `room` metres of it, all the way from a to b? (The first two metres are let off: it may be low where it is.)"""
        far = float(np.linalg.norm(b - a))
        f = np.arange(2.0, max(far, 2.01), .5)[:, None] / max(far, 1e-6)
        p = a + f * (b - a)
        return bool((p[:, 1] >= sea_floor(self.geo, p[:, 0], p[:, 2]) + room).all())

    # ------------------------------------------------------------------------------------------------ the shoal: habits that drift

    def _begin_shoal(self, s, who, rng):
        h = s["shoal"]
        box = np.array([h["water"][a] for a in "xyz"], float)
        mid = rng.uniform(box[:, 0] * .5 + box.mean(1) * .5, box[:, 1] * .5 + box.mean(1) * .5)
        off = rng.normal(0, 1, (len(who), 3)) * h["spread"]
        st = {"h": h, "who": who, "box": box, "mid": mid, "mid_to": mid.copy(), "off": off, "off_to": off.copy(), "wob": rng.normal(0, .3, len(who)), "tight": 1.0, "rng": rng}
        self._places(st)
        return st

    def _places(self, st):
        who, b = st["who"], st["mid"] + st["off"] * st["tight"]
        floor = sea_floor(self.geo, b[:, 0], b[:, 2])
        if self.night > 0:                                                       # at dusk into the rocks: its water is squeezed down over the rock
            b[:, 1] = floor + .3 + (b[:, 1] - st["box"][1, 0]) * (1 - self.night * (1 - self.scene["night"]["low"]))
        b[:, 1] = np.clip(b[:, 1], floor + .3 + self.life.high[who], self.geo["top"] - .4)
        b[:, 2] = np.minimum(b[:, 2], -.6)
        for c in self.geo["balls"][:self.geo["boulders"]]:                       # no fish means to be in a rock: out over its side
            d = b - c[:3]
            r = np.maximum(np.linalg.norm(d, axis=1), 1e-6)
            room = c[3] + self.life.high[who] + .5 * self.L[who] + .04
            b = np.where((r < room)[:, None], c[:3] + (d + [0, .3, 0]) / np.linalg.norm(d + [0, .3, 0], axis=1)[:, None] * room[:, None], b)
        self.base[who] = b
        self.heading[who] = self.upstream + st["wob"]

    def _shoal(self, st, dt):
        """Now and then, each on its own clock, the shoal's middle and each fish's own place in it get somewhere new to be, and ease towards it. Nothing jumps."""
        h, rng, who, box = st["h"], st["rng"], st["who"], st["box"]
        if rng.random() < dt / h["drift_s"]:
            st["mid_to"] = rng.uniform(box[:, 0], box[:, 1])
        again = rng.random(len(who)) < dt / h["own_s"]
        st["off_to"][again] = rng.normal(0, 1, (int(again.sum()), 3)) * h["spread"]
        for name, pace in (("mid", h["ease"][0]), ("off", h["ease"][1])):
            gap = st[name + "_to"] - st[name]
            far = np.maximum(np.linalg.norm(gap, axis=-1, keepdims=True), 1e-9)
            st[name] = st[name] + gap / far * np.minimum(far, pace * dt)
        st["wob"] += -st["wob"] * dt / 20 + .3 * math.sqrt(2 * dt / 20) * rng.normal(0, 1, len(who))
        scared = float((self.life.alarm[who] > .3).mean()) if len(who) else 0.0
        st["tight"] += ((h["closer"] if scared > .1 else 1.0) - st["tight"]) * dt / 2.0
        self._places(st)

    # ------------------------------------------------------------------------------------------------ a tick

    def live(self):
        lf, b, dt = self.life, self.b, self.dt
        if self.night != self._night:
            self._night = self.night
            lf.set_night(self.night)
        if self.tick % 2 == 0:                                                      # (a stem goes a millimetre or two in a tick)
            self.stems.set(self.water, self.t)
        else:                                                                       # (the swell takes 6 s and more: its pull is a hundredth out at most)
            self.felt_water = self.water.full(b.X, self.t)
        vel, acc, moved, slow = self.felt_water
        moved = moved.copy()
        if self.tick % 30 == 1:
            for st in self.shoals.values():
                self._shoal(st, 30 * dt)
        moved[self.rests] = 0.0
        slow_ = np.where(self.rests[:, None], 0.0, slow)
        lf.ride = moved
        lf.step(dt, b.X, np.ascontiguousarray(b.fwd), np.ascontiguousarray(b.vel + slow_), slow_, ride=moved)
        lf.give(b)
        b.coast[:] = lf.coast & (lf.alarm < .3)
        self._swimmers()
        self.felt.grip[:] = np.where(lf.folded, 1.0, 0.0)
        o, mu = b.p.owner, b.p.mu
        for _ in range(SUBSTEPS):
            push = self.felt.press(b.swim, self.S, dt / SUBSTEPS)
            push += mu[:, None] * acc[o]                                            # the swell's pressure: a body at rest goes with the water
            b.step(dt / SUBSTEPS, vel, push)
        self.touched_by(self.felt)
        for _, what, i in lf.news():
            if what in ("sees off", "passes", "breathes"):
                self.note(f"{self.names[self.kind[i]]}_{what.replace(' ', '_')}", i)
            else:
                self.note(what.replace(" ", "_"), i, quiet=True)

    def _swimmers(self):
        """The shark and the seal go where their nose goes: they ask for a heading no further off it than a bend can take them, and never for no way at all."""
        b, lf = self.b, self.life
        for i in self.big:
            if lf.still[i]:
                continue
            w, f = b.want[i], b.fwd[i]
            flat = math.hypot(w[0], w[2])
            yaw = math.atan2(f[0], -f[2])
            off = min(max(LF.wrap(math.atan2(w[0], -w[2]) - yaw), -.8), .8) if flat > .05 * lf.pace[i] else 0.0
            speed = max(math.sqrt(flat * flat + w[1] * w[1]), self.least[i])
            up = min(max(w[1], -self.steep[i] * speed), self.steep[i] * speed)
            go = max(math.sqrt(max(speed * speed - up * up, 0.0)), .5 * speed)
            b.want[i] = math.sin(yaw + off) * go, up, -math.cos(yaw + off) * go
            b.stay[i] = False

    # ------------------------------------------------------------------------------------------------ what the platform asks of it

    def write(self, records):
        for s in self.cast.species:
            who = self.cast.slots(s["name"])
            st = self.b.state(who)
            if "range" in s:
                st |= {"pect": 0.0, "pamp": 0.0, "k": 0 * st["k"], "x": 0 * st["x"]}
            base.write_bodies(records[s["name"]], self.b.X[who], self.b.R[who], **st)

    def ask(self, species, what):
        """`pass`, `visit`: it goes by the house next, which is where the scene's file says some of the places it travels between lie. Else an urge comes up."""
        lf, k = self.life, self.names.index(species)
        if what in ("pass", "visit"):
            free = [i for i in lf.who[k] if lf.does[i] is not None and lf.does[i].name == "travel" and not self.called[i]]
            if free:
                self.called[free[0]] = True
            return bool(free)
        if EVENT_URGE[what] in ("hang", "shift"):                                   # the one it is at is over: it goes to another place
            at_it = [i for i in lf.who[k] if lf.does[i] is not None and lf.does[i].name == EVENT_URGE[what]]
            free = [i for i in at_it if "until" in lf.mem[i]]
            if free:
                i = int(lf.rng.choice(free))
                lf.mem[i]["until"] = lf.mem[i]["shift"] = lf.t
            return bool(at_it)                                                      # (with none at rest, one is on its way already)
        return lf.event(f"{species}_{EVENT_URGE[what]}")

    WORDS = {"patrol": "patrols", "charge": "sees off", "breathe": "breathes", "flee": "flees", "pick": "picks"}

    def doing(self):
        return {i: self.WORDS[do] for i, do in enumerate(self.life.on) if do in self.WORDS}

    def surge(self):
        return self.water.params(self.t, self.sent_at)

    def stats(self):
        return {"doing": self.life.report()["doing"], "asleep": int(self.life.asleep.sum())}


# ---------------------------------------------------------------------------------------------------------------- for the counter (tools/encounters.py)

def hidden(world, eye, X) -> np.ndarray:
    """Which places a viewer cannot see: the ledge or a boulder in the way, or the plants' blades over all but kelp.json `seen.blades.least` of the
    animal (a sight line through each column, by how much of it the drawn blades cover: aquarium/tools/kelp_seen.py)."""
    from aquarium.tools import kelp_seen
    return kelp_seen.hidden(world, eye, X)


SEEN = {"hidden": hidden}


if __name__ == "__main__":                      # compile the loops into the cache the service reads, and time a step
    import time
    w = World(None, 1)
    took = []
    for k in range(900):
        t = time.thread_time()
        w.step()
        took.append(time.thread_time() - t)
    took = np.array(took) * 1000
    print(f"{w.cast.n} animals, a step: middle {np.median(took):.2f} ms, 95 in 100 under {np.percentile(took, 95):.2f}; {w.report()}")
