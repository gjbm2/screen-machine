"""The kelp forest's world: its animals living in its set by their own habits. Nothing is scheduled and nothing knows where the TVs are:
what a viewer sees follows from the numbers in aquarium/scene/kelp.json (aquarium/tools/kelp_encounters.py counts it). Written to the scene
switch's interface (docs/AQUARIUM_NEW_SCENE.md, section 3; aquarium/exhibits/README.md): World and Cast, and EVENTS.

Frame: metres at life size; the glass is z = 0 and the water z < 0; x to the viewer's right, 0 midway between the TVs; y = 0 the TVs' middle.

Three parts, kept apart (owner, 24 Dec: an animal's habits choose what its fins and body do, never where its body goes):
  the urges (`World._urges`, twice a second)   each animal's own clocks: where it would like to be just now (`spot`) and how fast it
                                               would go there (`go`). A kind lives in one of five ways (the row's `habit.place`):
                                                 shoal      a place of its own in a shoal whose middle drifts (blacksmith)
                                                 posts      beside a plant, at some height; now and then to another plant (rockfish, perch, senorita)
                                                 territory  by its hole under a boulder; patrols its patch, charges what comes near (garibaldi)
                                                 perch      sits on a boulder; shifts every few minutes (gopher rockfish)
                                                 lanes      travels between far places, a range much bigger than the windows (shark, seal)
  the look round (`_wants`, 20 times a second) what each one WANTS of the water this moment: a velocity. Towards its spot, round the
                                               plants and the boulders, off the glass, the rock and the surface, away from what it fears,
                                               not too near its neighbours. It knows nothing of how a fish moves.
  the bodies (kelp_body.Bodies, every tick)    the fish as bodies on aquarium/service/world/swim.py: the wish becomes rowing strokes or
                                               tail beats, and where the fish then is, is the water's answer.
The plants are not animals and are not in the wire record: the world knows each as a stem that follows the swell (the scene's
`set.column`, fitted to the motion stage's plant model), which no animal enters.

The wire record (aquarium/service/protocol.py REC) of every animal: p, q where its frame is (the beat's swing in it); phase the tail's beat
in turns; amp its strength, 0 a glide .. 1 the full drawn swing; bend the spine's steady bend, 1 = 1.3 rad to the right; pect the side
fins' stroke in turns; pamp their effort 0..1 (0: held still); k[0], k[1] the left and the right fin's push forward and k[2] both fins'
push upward, each -1..1 (a fish that turns on the spot has k[0] = -k[1]). No species has numbers beyond the record ("extra").
The state message's SURGE is the first swell train and the tide: direction x, z; half travel at the surface (m); wavenumber; angular
frequency; phase, which stands still (what is at rest at x is carried by half travel * cos(k . x - frequency * time + phase) along the
direction: `World.surge`); tide x, z (m/s).
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
from numba import njit

from aquarium.service import protocol as P
from aquarium.service.world import kelp_body as KB

SCENE = Path(__file__).resolve().parents[2] / "scene" / "kelp.json"
DT = 1 / 60
THINK = 3                     # ticks between looks round: 20 a second
URGE = 30                     # ticks between a fish's consulting its clocks: twice a second
PIVOT = 0.3                   # of its length from the snout: where a body's own origin is
EVENTS = ("shark_pass", "seal_visit", "seal_breathe", "garibaldi_patrol", "rockfish_move", "perch_move", "senorita_move", "gopher_shift")


def load(scene_dir=None, scene: Path | None = None) -> dict:
    """The scene's file: the one given, else the published slot's, else the repo's own."""
    if scene is None:
        slot = Path(scene_dir) / "kelp.json" if scene_dir else None
        scene = slot if slot is not None and slot.exists() else SCENE
    return json.loads(Path(scene).read_text())


def geometry(scene: dict) -> dict:
    """The set as arrays. balls: x, y, z, radius, 1 (the boulders first, in the scene's order, then every plant's holdfast). cols: every
    plant's x, z, foot, top, radius of its column of blades, lean of its top (tall plants, young plants, the near frond)."""
    w, s = scene["water"], scene["set"]
    lg, col = s["ledge"], s["column"]
    top = lambda d: lg["top"] + lg["rise"] * d                                            # noqa: E731
    balls = [[x, top(d) + r * (1 - 2 * sunk), -d, r, 1.0] for x, d, r, sunk in s["boulders"]]
    cols = []
    for x, d, r, lean in s["tall"]:
        cols.append([x, -d, w["bed"], w["surface"], r, lean])
        balls.append([x, w["bed"] + .04, -d, col["holdfast"][0], 1.0])
    for x, d, r, lean in s["young"] + [s["frond"]]:
        cols.append([x, -d, top(d), w["surface"], r, lean])
        balls.append([x, top(d) + .04, -d, col["holdfast"][1], 1.0])
    return {"ledge": np.array([lg["top"], lg["rise"], lg["edge_x"], lg["edge_run"]], float), "balls": np.array(balls, float), "cols": np.array(cols, float),
            "table": np.array(col["sway"], float), "stem": float(col["stem"]), "late_s": float(col["late_s"]), "boulders": len(s["boulders"]),
            "tall": len(s["tall"]), "bed": float(w["bed"]), "top": float(w["surface"])}


def lengths(row: dict, seed: int) -> np.ndarray:
    """Each animal's length, the same for the cast's roster and for the world."""
    return np.random.default_rng([seed, 3, row["id"]]).uniform(*row["length"], row["count"])


class Cast:
    def __init__(self, seed: int, path: Path | None = None, scene: dict | None = None):
        self.scene = scene or load(scene=path)
        self.species = sorted(self.scene["species"], key=lambda s: s["id"])
        self.first, n = {}, 0
        for s in self.species:
            if s["count"] > s["capacity"]:
                raise ValueError(f"{s['name']}: count {s['count']} is over its capacity {s['capacity']}")
            self.first[s["id"]] = n
            n += s["count"]
        self.n, self.world_seed = n, seed
        self.seed = np.random.default_rng([seed, 1]).integers(1, 2**32, n, dtype=np.uint32)

    def roster(self) -> np.ndarray:
        """Every mesh is one metre long: an animal's scale is its length."""
        r = np.zeros(self.n, P.ROST)
        for s in self.species:
            at = slice(self.first[s["id"]], self.first[s["id"]] + s["count"])
            r["slot"][at], r["species"][at], r["tint"][at], r["seed"][at] = np.arange(at.start, at.stop), s["id"], 255, self.seed[at]
            r["scale"][at] = lengths(s, self.world_seed)
        return r

    def control_list(self) -> list[dict]:
        return [{k: s[k] for k in ("id", "name", "mesh", "capacity", "wpo_cm")} for s in self.species]


# ----------------------------------------------------------------------------------------------------------- the look round

@njit(cache=True)
def _seg(p1, q1, p2, q2, out):
    """How near two straight bodies come (each from its snout p to its tail tip q): the distance, and in `out` the way from the second's
    nearest point to the first's."""
    d1 = q1 - p1
    d2 = q2 - p2
    r = p1 - p2
    a, e, f = d1 @ d1, d2 @ d2, d2 @ r
    c, b = d1 @ r, d1 @ d2
    den = a * e - b * b
    s = min(max((b * f - c * e) / den, 0.0), 1.0) if den > 1e-12 else 0.0
    t = (b * s + f) / e if e > 1e-12 else 0.0
    if t < 0.0:
        t, s = 0.0, min(max(-c / a, 0.0), 1.0) if a > 1e-12 else 0.0
    elif t > 1.0:
        t, s = 1.0, min(max((b - c) / a, 0.0), 1.0) if a > 1e-12 else 0.0
    for i in range(3):
        out[i] = p1[i] + d1[i] * s - p2[i] - d2[i] * t
    return math.sqrt(out[0] ** 2 + out[1] ** 2 + out[2] ** 2)


@njit(cache=True)
def _round(a, wgt, s, dx, dz, vx, vz, odd):
    """Past a thing that stands in the way (a boulder, a plant): out from it, and round it on the side it was already going."""
    d = max(math.sqrt(dx * dx + dz * dz), 1e-6)
    rx, rz = dx / d, dz / d
    tx, tz = -rz, rx
    side = tx * vx + tz * vz
    sign = 0.0 if vx == 0.0 and vz == 0.0 else (1.0 if side > 1e-4 else -1.0 if side < -1e-4 else odd)
    a[0] += wgt * s * (.7 * rx + .6 * sign * tx)
    a[2] += wgt * s * (.7 * rz + .6 * sign * tz)


@njit(cache=True)
def _near(room, off):
    """How far a thing's push reaches (metres from it) on an animal whose own place is `off` metres from it: not as far as that place, or it
    could never settle there but would be driven round and round it."""
    return min(room, max(.8 * off, .06))


@njit(cache=True)
def _wants(dt, X, fwd, xi, flow, disp, slow, L, girth, mass, rank, kind, spot, go, slack, apart, look, keep, clear, holds, sits, hang, alarm, flee, pace, fastest,
           ledge, bed, top, balls, cols, sway, table, stem, box, want, stay, bump, gap):
    """What every animal wants of the water just now (`want`, m/s through the water), from where it would like to be and what is round it.
    Also: `hang` (it is where it likes to be, and wants to go nowhere), `alarm` (0 calm .. 1 frightened), `bump` (another skin pressed
    against its own: an acceleration, for the bodies' step), `gap` (metres to the nearest other skin), `stay` (it keeps its place and heading).
    An animal with a place holds it against the rock and the plants it sees, not against the water: what the tide and the eddies would take
    from it (`slow`) it rows back."""
    n = X.shape[0]
    norm = math.sqrt(1 + ledge[3] * ledge[3])
    at = np.empty(3)
    hi, ti, hj, tj, vec, a, v, p = np.empty(3), np.empty(3), np.empty(3), np.empty(3), np.empty(3), np.empty(3), np.empty(3), np.empty(3)
    calm = math.exp(-dt / 1.0)
    for i in range(n):
        alarm[i] *= calm
        gap[i] = 9.0
        for c in range(3):
            bump[i, c] = 0.0
    for i in range(n):
        # towards its place (which rides the swell with the water it is in)
        dist = 0.0
        for c in range(3):
            at[c] = spot[i, c] + (disp[i, c] if holds[i] else 0.0)
            v[c] = at[c] - X[i, c]
            dist += v[c] * v[c]
            a[c] = 0.0
        dist = math.sqrt(dist)
        if holds[i]:
            if hang[i] and dist > 1.7 * slack[i]:
                hang[i] = False
            elif not hang[i] and dist < slack[i]:
                hang[i] = True
        else:
            hang[i] = False
        sp = 0.0 if hang[i] else (min(go[i], 1.5 * dist + .2 * go[i]) if holds[i] else go[i])
        for c in range(3):
            v[c] = v[c] / max(dist, 1e-6) * sp
        odd = 1.0 if i % 2 else -1.0
        hw = girth[i]
        # the other animals: it flees what it fears, keeps its distance from its own kind and its betters, and skins press each other apart
        for c in range(3):
            hi[c], ti[c] = X[i, c] + fwd[i, c] * PIVOT * L[i], X[i, c] - fwd[i, c] * (1 - PIVOT) * L[i]
        for j in range(n):
            if j == i:
                continue
            fl = flee[kind[i], kind[j]]
            reach = .7 * (L[i] + L[j]) + max(fl, apart[i], .3)
            dx, dy, dz = X[i, 0] - X[j, 0], X[i, 1] - X[j, 1], X[i, 2] - X[j, 2]
            if dx * dx + dy * dy + dz * dz > reach * reach:
                continue
            for c in range(3):
                hj[c], tj[c] = X[j, c] + fwd[j, c] * PIVOT * L[j], X[j, c] - fwd[j, c] * (1 - PIVOT) * L[j]
            d = _seg(hi, ti, hj, tj, vec)
            g = d - hw - girth[j]
            if g < gap[i]:
                gap[i] = g
            if d < 1e-6:
                vec[0], vec[1], vec[2], d = 0.0, odd, 0.0, 1.0
            near = max(g, 0.0)
            if fl > 0.0 and g < fl:
                s = 1 - near / fl
                for c in range(3):
                    a[c] += vec[c] / d * (s * s + s) * 1.5 * pace[i]
                alarm[i] = max(alarm[i], min(1.5 * s, 1.0))
            elif rank[j] >= rank[i]:
                room = apart[i] * (1.0 if kind[j] == kind[i] else .6)
                if g < room:
                    s = 1 - near / room
                    for c in range(3):
                        a[c] += vec[c] / d * (s * s + s) * .8 * pace[i]
            press = .02 + .08 * min(L[i], L[j])
            if g < press:
                share = 2 * mass[j] / (mass[i] + mass[j])
                closing = min(((xi[i, 0] - xi[j, 0]) * vec[0] + (xi[i, 1] - xi[j, 1]) * vec[1] + (xi[i, 2] - xi[j, 2]) * vec[2]) / d, 0.0)
                f = share * (KB.SKIN * KB.SKIN * (press - g) - 2 * KB.SKIN * closing)
                for c in range(3):
                    bump[i, c] += vec[c] / d * f
        # the set, felt where it is and where its snout will be in a moment
        through = math.sqrt((xi[i, 0] - flow[i, 0]) ** 2 + (xi[i, 1] - flow[i, 1]) ** 2 + (xi[i, 2] - flow[i, 2]) ** 2)
        for probe in range(2):
            wgt = (1.0 if probe == 0 else .8) * pace[i]
            ahead = 0.0 if probe == 0 else PIVOT * L[i] + through * look[i]
            for c in range(3):
                p[c] = X[i, c] + fwd[i, c] * ahead
            turn = max(box[4], 1.2 * L[i])
            s = _clip((1 - (box[3] - hw - p[2]) / turn), 0.0, 1.5)             # the glass
            a[2] -= wgt * (s * s + s)
            s = _clip(1 - (p[2] - box[2]) / turn, 0.0, 1.5)                    # the far end of its range, and its sides
            a[2] += wgt * (s * s + s)
            s = _clip(1 - (p[0] - box[0]) / turn, 0.0, 1.5)
            a[0] += wgt * (s * s + s)
            s = _clip(1 - (box[1] - p[0]) / turn, 0.0, 1.5)
            a[0] -= wgt * (s * s + s)
            room = _near(.3 + .6 * L[i], top - hw - .05 - at[1])               # what it chose to be near does not press on it there
            s = _clip(1 - (top - hw - .05 - p[1]) / room, 0.0, 1.5)            # the surface
            a[1] -= wgt * (s * s + s)
            room = .25 + .5 * L[i]
            fy = KB._floor(p[0], p[2], ledge, bed)
            under = _near(room, at[1] - hw - KB._floor(at[0], at[2], ledge, bed) - clear[i])
            s = _clip(1 - (p[1] - hw - fy - clear[i]) / under, 0.0, 1.5)        # the rock under it
            a[1] += wgt * (s * s + s)
            if p[1] - hw < ledge[0] - ledge[1] * p[2] + .2:                      # the ledge's face, for one that is below its top
                out = (ledge[2] + ledge[3] * p[2] - p[0]) / norm - hw
                if out > -.3:
                    s = _clip(1 - out / room, 0.0, 1.5)
                    f = wgt * (s * s + s)
                    a[0] -= f / norm
                    a[2] += f * ledge[3] / norm
                    a[1] += .6 * f
            if not sits[i]:
                for j in range(balls.shape[0]):                                 # boulders and holdfasts
                    dx, dy, dz = p[0] - balls[j, 0], p[1] - balls[j, 1], p[2] - balls[j, 2]
                    d = math.sqrt(dx * dx + dy * dy + dz * dz)
                    off = d - balls[j, 3] - hw
                    if off < room:
                        wide = room
                        if holds[i]:
                            wide = _near(room, math.sqrt((at[0] - balls[j, 0]) ** 2 + (at[1] - balls[j, 1]) ** 2 + (at[2] - balls[j, 2]) ** 2) - balls[j, 3] - hw)
                        s = _clip(1 - off / wide, 0.0, 1.5)
                        s = s * s + s
                        _round(a, wgt, s, dx, dz, v[0], v[2], odd)
                        a[1] += wgt * s * .7 * dy / max(d, 1e-6)
            for j in range(cols.shape[0]):                                      # the plants
                if p[1] - hw > cols[j, 3] or p[1] + hw < cols[j, 2]:
                    continue
                dx, dz = p[0] - cols[j, 0], p[2] - cols[j, 1]
                r = stem + keep[i] * (cols[j, 4] - stem)
                far = r + hw + room + 1.2                                       # (its lean and its sway are inside this)
                if dx * dx + dz * dz > far * far:
                    continue
                ax, az = KB._axis(j, p[1], cols, sway, table)
                dx, dz = p[0] - ax, p[2] - az
                off = math.sqrt(dx * dx + dz * dz) - r - hw
                if off < room:
                    wide = room
                    if holds[i]:
                        ax, az = KB._axis(j, at[1], cols, sway, table)
                        wide = _near(room, math.sqrt((at[0] - ax) ** 2 + (at[2] - az) ** 2) - r - hw)
                    s = _clip(1 - off / wide, 0.0, 1.5)
                    _round(a, wgt, s * s + s, dx, dz, v[0], v[2], odd)
        size = math.sqrt(a[0] * a[0] + a[1] * a[1] + a[2] * a[2])
        stay[i] = hang[i] and size < .35 * pace[i]
        if stay[i]:
            if sits[i]:
                want[i, 0], want[i, 1], want[i, 2] = 0.0, 0.0, 0.0
            else:
                for c in range(3):
                    want[i, c] = a[c] - slow[i, c]
            continue
        press = size / max(pace[i], 1e-6)
        w0, w1, w2 = v[0] / (1 + press) + a[0], v[1] / (1 + press) + a[1], v[2] / (1 + press) + a[2]
        most = fastest[i] if alarm[i] > .3 else 1.3 * max(go[i], pace[i])
        if holds[i]:
            w0, w1, w2 = w0 - slow[i, 0], w1 - slow[i, 1], w2 - slow[i, 2]
        size = math.sqrt(w0 * w0 + w1 * w1 + w2 * w2)
        if size > most:
            w0, w1, w2 = w0 * most / size, w1 * most / size, w2 * most / size
        want[i, 0], want[i, 1], want[i, 2] = w0, w1, w2


@njit(cache=True)
def _clip(v, lo, hi):
    return lo if v < lo else hi if v > hi else v


# ----------------------------------------------------------------------------------------------------------- the world

class World:
    dt = DT

    def __init__(self, scene_dir=None, seed: int = 0, views: list[dict] | None = None, night: float = 0.0, scene: Path | None = None):
        sc = load(scene_dir, scene)
        self.cast = Cast(seed, scene=sc)
        self.scene, self.rows = sc, self.cast.species
        self.rng = np.random.default_rng([seed, 2])
        self.geo = g = geometry(sc)
        self.names = [r["name"] for r in self.rows]
        self.tick, self.t, self.night = 0, 0.0, float(night)
        self.sea0 = 0.0                                                            # the water's clock when the world's is 0 (a film sets it to its plants' own)
        n = self.cast.n
        self.n = n
        self.kind = np.concatenate([np.full(r["count"], k) for k, r in enumerate(self.rows)]).astype(np.int64)
        self.who = [np.flatnonzero(self.kind == k) for k in range(len(self.rows))]
        self.L = np.concatenate([lengths(r, seed) for r in self.rows])
        per = lambda f: np.concatenate([np.full(r["count"], float(f(r))) for r in self.rows])            # noqa: E731
        self.rank = per(lambda r: r["rank"]).astype(np.int64)
        self.girth = np.concatenate([.5 * max(r["body"]["wide"], .6 * r["body"]["deep"]) * self.L[self.who[k]] for k, r in enumerate(self.rows)])
        self.cruise = per(lambda r: r["swim"]["cruise_bl"]) * self.L
        self.fastest = per(lambda r: r["swim"]["burst_bl"]) * self.L
        self.apart = per(lambda r: r["habit"]["apart"]) * self.L
        self.look = np.where(self.L > .8, 2.5, .8)                                 # seconds ahead its snout feels for the set: a big body needs longer
        self.keep = per(lambda r: r["habit"].get("column", .6))
        self.sits = per(lambda r: r["habit"]["place"] == "perch") > 0
        self.clear = np.where(self.sits, 0.0, .08 + .3 * self.L)                   # metres of water it likes between its belly and the rock
        self.holds = per(lambda r: r["habit"]["place"] != "lanes") > 0
        self.flee = np.zeros((len(self.rows), len(self.rows)))
        for k, r in enumerate(self.rows):
            for name, metres in r["reacts"]["flee"].items():
                self.flee[k, self.names.index(name)] = metres
        rg = sc["range"]
        self.box = np.array([rg["x"][0], rg["x"][1], rg["z"][0], rg["z"][1], rg["turn_m"]], float)
        self.spot, self.base, self.dart = np.zeros((n, 3)), np.zeros((n, 3)), np.zeros((n, 3))
        self.go, self.slack, self.face = self.cruise.copy(), per(lambda r: r["habit"].get("slack", 0.0)), self.rng.uniform(-np.pi, np.pi, n)
        self.pace = per(lambda r: r["habit"].get("go_bl", 0.0)) * self.L          # its easy pace to a place (lanes: set leg by leg)
        self.next_move, self.next_pick, self.pick_until = np.zeros(n), np.zeros(n), np.full(n, -1.0)
        self.hang, self.alarm = np.zeros(n, bool), np.zeros(n)
        self.coast, self.gait_until = np.zeros(n, bool), np.zeros(n)               # on a way of some length: a few beats, then a glide
        self.want_gap = np.full(n, 9.0)
        self.history, self.on = [], {}
        self.teleported = np.ones(n, bool)
        self.state = [None] * len(self.rows)                                       # each kind's own habit state
        tide = np.array(sc["water"]["tide"], float)
        self.upstream = float(np.arctan2(-tide[0], tide[1]))                       # the heading that faces the tide
        for k, r in enumerate(self.rows):
            getattr(self, "_begin_" + r["habit"]["place"])(k, r)
            for name, u in r["urges"].items():
                if "gap_s" in u:
                    clock = self.next_pick if name == "pick" else self.next_move
                    clock[self.who[k]] = self.rng.uniform(0, u["gap_s"][1], r["count"])      # each begins somewhere in the middle of its day
        self.spot[:] = self.base
        X = self.base.copy()
        self.bodies = KB.Bodies(self.rows, self.L, X, self.face.copy(), sc["water"], g, seed)
        self.touched0 = np.zeros(5, np.int64)
        for _ in range(180):                                                       # three seconds for bodies dealt a place to find their room
            self._step()
        self.touched0 = self.bodies.touched[:, 5:].sum(0)                          # what dealing them a place cost is not the animals' doing
        self.t0 = self.t

    # ------------------------------------------------------------------------------------------------ the set, for the urges

    def floor(self, x, z):
        lg = self.geo["ledge"]
        return np.where(np.asarray(x) > lg[2] + lg[3] * np.asarray(z), lg[0] - lg[1] * np.asarray(z), self.geo["bed"])

    def _off_boulders(self) -> None:
        """A place that a drifting shoal or a dart has brought into a boulder or against it moves out over its side: no fish means to be in a rock."""
        b, i = self.geo["balls"], np.flatnonzero(self.holds & ~self.sits)
        way = self.spot[i, None, :] - b[None, :, :3]
        d = np.linalg.norm(way, axis=2)
        room = b[None, :, 3] + self.girth[i, None] + .5 * self.L[i, None] + .04
        n, c = np.nonzero(d < room)
        if len(n):
            out = way[n, c] / np.maximum(d[n, c], 1e-6)[:, None] + [0, .3, 0]
            self.spot[i[n]] = b[c, :3] + out / np.linalg.norm(out, axis=1)[:, None] * room[n, c][:, None]

    def _free(self, p, hw) -> bool:
        """Is this a place a body could be: in the water, off the glass, over the rock, outside every boulder?"""
        if not (self.box[0] + 1 < p[0] < self.box[1] - 1 and self.box[2] + 1 < p[2] < -.35 - hw):
            return False
        if not (float(self.floor(p[0], p[2])) + hw + .1 < p[1] < self.geo["top"] - hw - .15):
            return False
        b = self.geo["balls"]
        return bool((np.linalg.norm(b[:, :3] - p, axis=1) > b[:, 3] + hw + .08).all())

    def _post(self, plant: int, frac: float, ang: float, off: float, hw: float) -> np.ndarray:
        """A place beside a plant: at `frac` of its height, `off` metres outside its column of blades, on the side `ang`."""
        c = self.geo["cols"][plant]
        r = c[4] + off + hw
        return np.array([c[0] + c[5] * min(1.0, 1.6 * frac) ** 1.5 + r * math.cos(ang), c[2] + frac * (c[3] - c[2]), c[1] + r * math.sin(ang)])

    # ------------------------------------------------------------------------------------------------ each way of living

    def _begin_shoal(self, k, r):
        h, who = r["habit"], self.who[k]
        box = np.array([h["water"][a] for a in "xyz"], float)
        mid = self.rng.uniform(box[:, 0] * .5 + box.mean(1) * .5, box[:, 1] * .5 + box.mean(1) * .5)
        off = self.rng.normal(0, 1, (len(who), 3)) * h["spread"]
        st = {"box": box, "mid": mid, "mid_to": mid.copy(), "off": off, "off_to": off.copy(), "wob": self.rng.normal(0, .3, len(who)), "tight": 1.0}
        self.state[k] = st
        self._shoal_places(k, r)

    def _shoal_places(self, k, r):
        st, who, h = self.state[k], self.who[k], r["habit"]
        low = self.scene["night"]["low"]
        b = st["mid"] + st["off"] * st["tight"]
        floor = self.floor(b[:, 0], b[:, 2])
        if self.night > 0:                                                       # at dusk into the rocks: its water is squeezed down over the rock
            b[:, 1] = floor + .3 + (b[:, 1] - st["box"][1, 0]) * (1 - self.night * (1 - low))
        b[:, 1] = np.clip(b[:, 1], floor + .3 + self.girth[who], self.geo["top"] - .4)
        b[:, 2] = np.minimum(b[:, 2], -.6)
        self.base[who] = b
        self.face[who] = self.upstream + st["wob"]

    def _urge_shoal(self, k, r, dt):
        """Habits that drift: now and then (each on its own clock) the shoal's middle and each fish's own place in it get a new place to
        be, and ease towards it at a drift's pace. Nothing jumps."""
        st, who, h = self.state[k], self.who[k], r["habit"]
        box = st["box"]
        if self.rng.random() < dt / h["drift_s"]:
            st["mid_to"] = self.rng.uniform(box[:, 0], box[:, 1])
        again = self.rng.random(len(who)) < dt / h["own_s"]
        st["off_to"][again] = self.rng.normal(0, 1, (int(again.sum()), 3)) * h["spread"]
        for name, pace in (("mid", h["ease"][0]), ("off", h["ease"][1])):
            gap = st[name + "_to"] - st[name]
            far = np.maximum(np.linalg.norm(gap, axis=-1, keepdims=True), 1e-9)
            st[name] = st[name] + gap / far * np.minimum(far, pace * dt)
        st["wob"] += -st["wob"] * dt / 20 + .3 * math.sqrt(2 * dt / 20) * self.rng.normal(0, 1, len(who))
        scared = float((self.alarm[who] > .3).mean())
        st["tight"] += ((r["reacts"]["closer"] if scared > .1 else 1.0) - st["tight"]) * dt / 2.0
        self._shoal_places(k, r)

    def _begin_posts(self, k, r):
        h, who = r["habit"], self.who[k]
        cols = self.geo["cols"]
        ok = np.flatnonzero(-cols[:, 1] <= h["plants_m"])                          # the plants round which this stock lives
        st = {"plants": ok, "plant": self.rng.choice(ok, len(who))}
        self.state[k] = st
        for j, i in enumerate(who):
            self.base[i] = self._new_post(k, r, i, int(st["plant"][j]))

    def _new_post(self, k, r, i, plant):
        h = r["habit"]
        high = h["height_tall"] if plant < self.geo["tall"] else h["height"]
        for _ in range(12):
            p = self._post(plant, self.rng.uniform(*high), self.rng.uniform(0, 2 * np.pi), self.rng.uniform(*h["off"]), self.girth[i])
            if self._free(p, self.girth[i]):
                return p
        return self.base[i] if self.base[i].any() else self._post(plant, .7, np.pi, h["off"][1], self.girth[i])

    def _urge_posts(self, k, r, dt):
        st, who, h = self.state[k], self.who[k], r["habit"]
        cols, u = self.geo["cols"], r["urges"]["move"]
        for j in np.flatnonzero(self.t >= self.next_move[who]):                  # only those whose clock has run out: a few a minute
            i = who[j]
            here = cols[st["plant"][j]]
            d = np.hypot(cols[st["plants"], 0] - here[0], cols[st["plants"], 1] - here[1])
            near = st["plants"][(d < h["hop_m"]) & (d > 0)]
            if len(near):
                if self.rng.random() < h["together"]:                            # to where the others of its kind are
                    mid = self.bodies.X[who].mean(0)
                    w = 1 / (.5 + np.hypot(cols[near, 0] - mid[0], cols[near, 1] - mid[2])) ** 2
                    st["plant"][j] = self.rng.choice(near, p=w / w.sum())
                else:
                    st["plant"][j] = self.rng.choice(near)
            self.base[i] = self._new_post(k, r, i, int(st["plant"][j]))
            self.face[i] = self.rng.uniform(-np.pi, np.pi)
            self.next_move[i] = self.t + self.rng.uniform(*u["gap_s"]) / self._lively()
            self._did(f"{r['name']}_move", i)

    def _begin_territory(self, k, r):
        h, who = r["habit"], self.who[k]
        st = {"home": np.zeros((len(who), 3)), "mid": np.zeros((len(who), 3)), "stops": [[] for _ in who], "pause": np.zeros(len(who)),
              "prey": np.full(len(who), -1), "until": np.zeros(len(who)), "rest": np.zeros(len(who))}
        for j, i in enumerate(who):
            b = self.geo["balls"][h["homes"][j % len(h["homes"])]]
            st["mid"][j] = b[:3]
            for _ in range(40):
                a = self.rng.uniform(0, 2 * np.pi)
                p = np.array([b[0] + (b[3] + .25) * math.cos(a), 0.0, b[2] + (b[3] + .25) * math.sin(a)])
                p[1] = float(self.floor(p[0], p[2])) + self.girth[i] + self.rng.uniform(*h["above"])
                if self._free(p, self.girth[i]):
                    break
            st["home"][j] = p
            self.base[i] = p
        self.state[k] = st

    def _patch(self, k, r, j, i):
        """Somewhere on its patch of rock."""
        st, h = self.state[k], r["habit"]
        for _ in range(20):
            a, d = self.rng.uniform(0, 2 * np.pi), h["radius"] * math.sqrt(self.rng.uniform(.15, 1))
            p = np.array([st["mid"][j, 0] + d * math.cos(a), 0.0, st["mid"][j, 2] + d * math.sin(a)])
            p[1] = float(self.floor(p[0], p[2])) + self.girth[i] + self.rng.uniform(*h["above"])
            if self._free(p, self.girth[i]) and p[0] > self.geo["ledge"][2] + self.geo["ledge"][3] * p[2] + .2:
                return p
        return st["home"][j]

    def _urge_territory(self, k, r, dt):
        st, who, h = self.state[k], self.who[k], r["habit"]
        ch, u, X = r["reacts"].get("charge"), r["urges"]["patrol"], self.bodies.X
        foes = np.isin(self.kind, [self.names.index(nm) for nm in (ch or {}).get("at", [])])
        for j, i in enumerate(who):                                              # two or three animals
            prey = st["prey"][j]
            if prey >= 0:                                                        # it is seeing something off: after it, until it is gone
                far = np.linalg.norm(X[prey] - st["mid"][j])
                if self.t > st["until"][j] or far > 1.6 * h["radius"] or np.linalg.norm(X[prey] - X[i]) > 2.5:
                    st["prey"][j], st["rest"][j] = -1, self.t + ch["rest_s"]
                    self.base[i] = st["home"][j] if not st["stops"][j] else st["stops"][j][0]
                    self.go[i] = self.pace[i]
                    self.on.pop(i, None)
                else:
                    self.base[i], self.go[i] = X[prey], .7 * self.fastest[i]
                    self.alarm[i] = max(self.alarm[i], .8)                       # it is roused: it beats its tail
                continue
            if ch and self.t > st["rest"][j]:
                d = np.linalg.norm(X - X[i], axis=1) - .5 * self.L
                d[i] = 9.0
                d[~foes] = 9.0
                d[np.linalg.norm(X - st["mid"][j], axis=1) > 1.3 * h["radius"]] = 9.0
                near = int(np.argmin(d))
                if d[near] < ch["within"]:
                    st["prey"][j], st["until"][j] = near, self.t + ch["for_s"]
                    self.on[i] = "charge"
                    self._did(f"{r['name']}_charge", i)
                    continue
            if st["stops"][j]:                                                   # on patrol: from stop to stop, a pause at each
                if self.hang[i] and st["pause"][j] <= 0:
                    st["pause"][j] = self.rng.uniform(*u["pause_s"])
                elif self.hang[i]:
                    st["pause"][j] -= dt
                    if st["pause"][j] <= 0:
                        st["stops"][j].pop(0)
                        self.base[i] = st["stops"][j][0] if st["stops"][j] else st["home"][j]
                        self.face[i] = self.rng.uniform(-np.pi, np.pi)
                        if not st["stops"][j]:
                            self.on.pop(i, None)
            elif self.t >= self.next_move[i]:
                st["stops"][j] = [self._patch(k, r, j, i) for _ in range(int(self.rng.integers(u["stops"][0], u["stops"][1] + 1)))]
                st["pause"][j] = 0.0
                self.base[i] = st["stops"][j][0]
                self.next_move[i] = self.t + self.rng.uniform(*u["gap_s"]) / self._lively()
                self.on[i] = "patrol"
                self._did(f"{r['name']}_patrol", i)

    def _begin_perch(self, k, r):
        who = self.who[k]
        b = self.geo["balls"][:self.geo["boulders"]]
        tops = np.stack([b[:, 0], b[:, 1] + b[:, 3], b[:, 2]], 1)
        tops = tops[(tops[:, 1] < self.geo["top"] - .6) & (tops[:, 2] < -1.0)]
        st = {"tops": tops, "at": self.rng.choice(len(tops), len(who), replace=False)}
        self.state[k] = st
        for j, i in enumerate(who):
            self.base[i] = tops[st["at"][j]] + [0, self.girth[i] * .6, 0]

    def _urge_perch(self, k, r, dt):
        st, who, h = self.state[k], self.who[k], r["habit"]
        for j in np.flatnonzero(self.t >= self.next_move[who]):
            i = who[j]
            d = np.linalg.norm(st["tops"] - st["tops"][st["at"][j]], axis=1)
            free = [q for q in np.argsort(d)[1:] if q not in st["at"] and d[q] < max(h["hop_m"], np.sort(d)[min(2, len(d) - 1)] + .01)]
            if free:
                st["at"][j] = int(self.rng.choice(free))
                self.base[i] = st["tops"][st["at"][j]] + [0, self.girth[i] * .6, 0]
                self.face[i] = self.rng.uniform(-np.pi, np.pi)
                self._did(f"{r['name']}_shift", i)
            self.next_move[i] = self.t + self.rng.uniform(*r["urges"]["shift"]["gap_s"]) / self._lively()

    def _begin_lanes(self, k, r):
        h, who = r["habit"], self.who[k]
        lanes = np.array(h["lanes"], float)
        for i in range(len(lanes)):                                              # a place in the rock is no place: the water over it that its belly is easy in
            low = KB._floor(lanes[i, 0], lanes[i, 2], self.geo["ledge"], self.geo["bed"]) + self.clear[who].max() + self.girth[who].max() + .15
            lanes[i, 1] = min(max(lanes[i, 1], low), self.geo["top"] - .4)
        far = np.flatnonzero(lanes[:, 4] == 0)
        st = {"lanes": lanes, "to": self.rng.choice(far, len(who)), "state": np.zeros(len(who), int), "until": np.zeros(len(who)),
              "burst": np.zeros(len(who)), "gliding": np.zeros(len(who), bool), "leg": self.rng.uniform(*h["go"], len(who))}
        self.state[k] = st
        for j, i in enumerate(who):
            start = lanes[self.rng.choice(far)]
            self.base[i] = start[:3] + self.rng.normal(0, 1.0, 3) * [1, .1, 1]
            self.face[i] = math.atan2(lanes[st["to"][j], 0] - start[0], -(lanes[st["to"][j], 2] - start[2]))
        if "breathe" in r["urges"]:
            self.next_move[who] = self.rng.uniform(*r["urges"]["breathe"]["gap_s"], len(who)) * self.rng.uniform(.3, 1, len(who))

    def _next_lane(self, k, r, j, i, house=None):
        """Where it goes next: one of the places far enough and near enough, with open water on the way, sooner one ahead of it than one behind;
        `house` True: one by the house."""
        st, h = self.state[k], r["habit"]
        lanes, X = st["lanes"], self.bodies.X[i]
        way = lanes[:, :3] - X
        d = np.linalg.norm(way, axis=1)
        f = self.bodies.fwd[i]
        ang = np.degrees(np.arccos(np.clip((way[:, [0, 2]] @ f[[0, 2]]) / np.maximum(np.hypot(way[:, 0], way[:, 2]) * max(np.hypot(f[0], f[2]), 1e-6), 1e-6), -1, 1)))
        ok = (d >= h["hop_m"][0]) & (d <= h["hop_m"][1])
        if house:
            ok = (lanes[:, 4] > 0) & (d >= 3.0)
        open_ = np.array([self._open(X, p, .5 * self.clear[i] + self.girth[i]) for p in lanes[:, :3]])       # it does not set off into the rock
        ok &= open_
        if not ok.any():
            ok = (d >= h["hop_m"][0]) & open_ if ((d >= h["hop_m"][0]) & open_).any() else d >= h["hop_m"][0]
        w = lanes[:, 3] / (1 + (ang / h["ahead_deg"]) ** 4)
        w = np.where(ok, w, 0.0)
        st["to"][j] = int(self.rng.choice(len(lanes), p=w / w.sum()))
        st["leg"][j] = self.rng.uniform(*h["go"])
        if lanes[st["to"][j], 4] > 0:
            self._did(f"{r['name']}_{'pass' if 'pass' in r['urges'] else 'visit'}", i)

    def _open(self, a, b, room: float) -> bool:
        """Is there water over the rock, `room` metres of it, all the way from a to b? (The first two metres are let off: it may be low where it is.)"""
        g, far = self.geo, float(np.linalg.norm(b - a))
        for f in np.arange(2.0, far, .5) / max(far, 1e-6):
            p = a + f * (b - a)
            if p[1] < KB._floor(p[0], p[2], g["ledge"], g["bed"]) + room:
                return False
        return True

    def _urge_lanes(self, k, r, dt):
        st, who, h = self.state[k], self.who[k], r["habit"]
        X, br = self.bodies.X, r["urges"].get("breathe")
        for j, i in enumerate(who):                                              # one animal of each kind
            if br:
                if st["state"][j] == 0 and self.t >= self.next_move[i]:         # it must breathe: up, from where it is
                    f = self.bodies.fwd[i]
                    p = np.array([X[i, 0] + 3 * f[0], self.geo["top"] - br["under"] - self.girth[i], min(X[i, 2] + 3 * f[2], -3.0)])
                    p[0] = np.clip(p[0], self.box[0] + 3, self.box[1] - 3)
                    st["state"][j], self.base[i], self.holds[i], self.slack[i] = 1, p, True, .6
                    self._did(f"{r['name']}_breathe", i)
                    self.on[i] = "breathe"
                if st["state"][j] == 1 and self.hang[i]:
                    st["state"][j], st["until"][j] = 2, self.t + self.rng.uniform(*br["for_s"])
                if st["state"][j] == 2 and self.t >= st["until"][j]:
                    st["state"][j], self.holds[i] = 0, False
                    self.next_move[i] = self.t + self.rng.uniform(*br["gap_s"])
                    self.on.pop(i, None)
                    self._next_lane(k, r, j, i)
                if st["state"][j] > 0:
                    self.go[i] = st["leg"][j]
                    continue
            if np.linalg.norm(st["lanes"][st["to"][j], :3] - X[i]) < h["arrive_m"]:
                self._next_lane(k, r, j, i)
            self.base[i] = st["lanes"][st["to"][j], :3]
            pace = st["leg"][j]
            if "beats" in h:                                                     # a seal: a few beats, then a glide
                if self.t >= st["burst"][j]:
                    st["gliding"][j] = not st["gliding"][j]
                    hz = r["swim"]["cruise_bl"] / r["swim"]["stride"]
                    st["burst"][j] = self.t + (self.rng.uniform(*h["glide_s"]) if st["gliding"][j] else self.rng.integers(h["beats"][0], h["beats"][1] + 1) / hz)
                pace *= h["glide"] if st["gliding"][j] else 1.15
            self.go[i] = pace

    # ------------------------------------------------------------------------------------------------ the urges

    def _lively(self) -> float:
        """How lively the forest is just now: 1 by day, the scene's `night.quiet` at full night."""
        return 1 - self.night * (1 - self.scene["night"]["quiet"])

    def _did(self, name: str, i: int) -> None:
        self.history.append((round(self.t, 1), name, int(i)))
        if len(self.history) > 4000:
            del self.history[:2000]

    def _picks(self, k, r) -> None:
        """A dart at a speck or a blade: a length or two from its place, and back."""
        u, who = r["urges"]["pick"], self.who[k]
        due = who[self.t >= self.next_pick[who]]
        if len(due):
            way = self.rng.normal(0, 1, (len(due), 3)) * [1, .6, 1]
            way /= np.linalg.norm(way, axis=1)[:, None]
            self.dart[due] = way * (self.rng.uniform(*u["reach_bl"], len(due)) * self.L[due])[:, None]
            self.pick_until[due] = self.t + u["for_s"]
            self.next_pick[due] = self.t + self.rng.uniform(*u["gap_s"], len(due)) / self._lively()

    def _urges(self, dt: float) -> None:
        for k, r in enumerate(self.rows):
            if r["habit"]["place"] != "lanes":
                self.go[self.who[k]] = self.pace[self.who[k]]
            getattr(self, "_urge_" + r["habit"]["place"])(k, r, dt)
            if "pick" in r["urges"]:
                self._picks(k, r)
        self._gaits()
        picking = self.t < self.pick_until
        self.spot[:] = self.base + self.dart * picking[:, None]
        self._off_boulders()
        self.go[picking] *= 2.0

    def _gaits(self) -> None:
        """A fish on its way somewhere (the row's `habit.gait`): some beats of the tail above its pace, then it lets itself glide until it is slow
        or nearly there. A frightened one does not glide."""
        for k, r in enumerate(self.rows):
            g = r["habit"].get("gait")
            if not g:
                continue
            for i in self.who[k]:                                                  # half a dozen animals
                way = np.linalg.norm(self.base[i] - self.bodies.X[i])
                if self.hang[i] or self.alarm[i] > .3 or way < 2.0 * self.L[i]:
                    self.coast[i], self.gait_until[i] = False, 0.0
                    continue
                if self.t >= self.gait_until[i]:
                    beating = self.coast[i] or self.gait_until[i] == 0.0           # it sets off with its tail
                    self.coast[i] = not beating
                    hz = r["swim"]["cruise_bl"] / r["swim"]["stride"]
                    self.gait_until[i] = self.t + (self.rng.integers(g["beats"][0], g["beats"][1] + 1) / hz if beating else self.rng.uniform(*g["glide_s"]))
                self.go[i] *= g["glide"] if self.coast[i] else g["burst"]

    # ------------------------------------------------------------------------------------------------ the interface

    def _step(self) -> None:
        self.tick += 1
        self.t = self.tick * DT
        b, g = self.bodies, self.geo
        if self.tick % URGE == 1:
            self._urges(URGE * DT)
        if self.tick % THINK == 1:
            _wants(THINK * DT, b.X, b.fwd, b.xi, b.vel, b.disp, b.slow, self.L, self.girth, b.mass, self.rank, self.kind, self.spot, self.go, self.slack, self.apart,
                   self.look, self.keep, self.clear, self.holds, self.sits, self.hang, self.alarm, self.flee, self.cruise, self.fastest,
                   g["ledge"], g["bed"], g["top"], g["balls"], g["cols"], b.sway, g["table"], g["stem"], self.box, b.want, b.stay, b.bump, self.want_gap)
            b.urgent[:] = self.alarm
            b.face[:] = self.face
            b.still[:] = self.sits & self.hang
            b.coast[:] = self.coast
        b.step(DT, self.t + self.sea0)

    def step(self) -> None:
        self._step()

    def event(self, name: str) -> bool:
        """`<species>_<what>`: the first free animal of that species does it now. Nothing here knows where the TVs are: a pass or a visit
        takes the animal by the house, which is where the scene's file says some of its lanes lie."""
        if name not in EVENTS:
            raise ValueError(f"no event {name!r}: one of {', '.join(EVENTS)}")
        species, do = name.split("_", 1)
        k = self.names.index(species)
        r, st, who = self.rows[k], self.state[k], self.who[k]
        if do in ("pass", "visit"):
            for j, i in enumerate(who):
                if st["state"][j] == 0:
                    self._next_lane(k, r, j, i, house=True)
                    return True
            return False
        if do == "breathe":
            free = [i for j, i in enumerate(who) if st["state"][j] == 0]
        elif do == "patrol":
            free = [i for j, i in enumerate(who) if not st["stops"][j] and st["prey"][j] < 0]
        else:
            free = list(who)
        if not free:
            return False
        self.next_move[free[0]] = self.t
        return True

    def set_night(self, level: float) -> None:
        self.night = float(np.clip(level, 0, 1))

    def surge(self) -> tuple:
        """The SURGE block: the first of the scene's two wave trains, as the plug-in takes it. It works out the water's own angle itself,
        omega * time - phase, and carries what is at rest at x by height * cos(k . x - angle) (SMStateLink.h, SurgePhase): so the phase stands
        still while the world's time runs. In `kelp_body._water` the same train carries by -height * sin(k . x - omega * t + ph), which is
        cos(k . x - omega * t + ph + pi / 2). The second train (0.045 m) has no room in the block: it and the eddies are in the scene's file, on
        the same clock, for a material that wants them."""
        wv, cur = self.bodies.wv[0], self.bodies.cur
        k = math.hypot(wv[2], wv[3])
        phase = (wv[4] + .5 * math.pi - wv[1] * self.sea0) % (2 * math.pi)
        return (wv[2] / k, wv[3] / k, wv[0], k, wv[1], float(phase), float(cur[0]), float(cur[1]))

    def message(self, seq: int, time: float, epoch: int = 1) -> bytes:
        from scipy.spatial.transform import Rotation
        b = self.bodies
        s = b.state()
        rec = np.zeros(self.n, P.REC)
        rec["p"] = P.unreal_pos(b.X)
        m = np.einsum("ij,bjk->bik", P.C, np.stack([-b.R[:, :, 2], b.R[:, :, 0], b.R[:, :, 1]], 2))      # Unreal's forward, right, up
        q = Rotation.from_matrix(m).as_quat()
        rec["q"] = np.rint(np.where(q[:, 3:] < 0, -q, q) * 32767)
        rec["phase"] = (np.mod(s["phase"], 1.0) * 65536).astype(np.int64) & 0xFFFF
        rec["pect"] = (np.mod(s["pect"], 1.0) * 65536).astype(np.int64) & 0xFFFF
        rec["amp"] = np.rint(np.clip(s["amp"], 0, 1) * 255)
        rec["pamp"] = np.rint(np.clip(s["pamp"], 0, 1) * 255)
        rec["bend"] = np.rint(np.clip(s["bend"] / 1.3, -1, 1) * 127)
        rec["k"] = np.rint(np.clip(s["k"], -1, 1) * 127)
        rec["flags"] = np.where(self.teleported, P.TELEPORT, 0)
        self.teleported[:] = False
        first = self.cast.first
        groups = [(r["id"], first[r["id"]], rec[first[r["id"]]:first[r["id"]] + r["count"]]) for r in self.rows]
        return P.pack_state(groups, self.surge(), seq=seq, time=time, epoch=epoch)

    def touched(self) -> dict:
        """How often a body's steering failed and the last resort's spring was felt, per animal-minute since the world began: at the glass,
        the surface, the rock, a boulder or holdfast, a plant's stem."""
        per = 60.0 / max((self.t - self.t0) * self.n, 1e-9)
        c = self.bodies.touched[:, 5:].sum(0) - self.touched0
        return {k: round(float(v) * per, 4) for k, v in zip(("glass", "surface", "rock", "boulder", "stem"), c)}

    def species(self) -> list[dict]:
        return self.cast.control_list()

    def report(self) -> dict:
        return {"active": self.n, "on": [f"{self.names[self.kind[i]]}_{do}" for i, do in sorted(self.on.items())], "night": self.night,
                "events": self.history[-5:], "touched": self.touched()}

    status = report


if __name__ == "__main__":                      # compile the loops into the cache the service reads, and time a step
    import time
    w = World(None, 1)
    t = time.perf_counter()
    for _ in range(600):
        w.step()
    print(f"{w.n} animals, {(time.perf_counter() - t) / 600 * 1000:.2f} ms a step, {len(w.message(0, 0.0))} bytes a message; {w.report()}")
