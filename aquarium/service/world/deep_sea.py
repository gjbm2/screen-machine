"""The deep sea: what lives in the lamplight outside two thick ports in one hull. One sea, both TVs look into it.

- anglerfish (deep_sea_angler.py) and comb jellies (deep_sea_comb.py): bodies on one swim.py Pieces and Swim, moved by their own fins and combs;
- lanternfish: rowing fish on the shared fins.py, in loose groups that hang nose up or nose down (life.py, with this file's own habits);
- siphonophores, a small swimming kind and one twelve metres long (deep_sea_strands.py): limp strings, drawn by their own bells.

Every number is in aquarium/scene/deep-sea.json. The current (flow.py) carries specks and animals alike along the hull. It would carry them all away
in half an hour: what it takes out at one side of the region comes in again at the other, far outside what either window looks at. Nothing is staged:
no animal is told where a window is, and what each TV shows follows from how many there are and what they do (aquarium/tools/deep_sea_encounters.py).

What each species' record means beyond protocol.py: the `record()` of its own file, and `SHAPES` here for the strings' points.
"""
from __future__ import annotations

import math

import numpy as np

from aquarium.service import shapes as SH
from aquarium.service.world import base
from aquarium.service.world import deep_sea_angler as AN
from aquarium.service.world import deep_sea_comb as CB
from aquarium.service.world import deep_sea_strands as ST
from aquarium.service.world import fins as FN
from aquarium.service.world import flow
from aquarium.service.world import life as LF
from aquarium.service.world import solids as SO
from aquarium.service.world import swim as W

VIEW = "deep-sea"
EVENTS = base.events(VIEW)
WIDTH = 300                                     # points in a row of the shape message
SHAPES = """Row r of the shape message, r under the rope's capacity (2): rope r, WIDTH points head to tail. Row 2: the small ones one after another, 40 points each, seven to a row; what
is left over is zero. x y z: from that animal's own record place, Unreal's axes, cm. w: for a point among its bells 0 to 100, how hard that bell is squirting now; for the rest 0 to 100, how
far its threads are out."""
SMALL = 7                                       # small siphonophores in a row


class Cast(base.Cast):
    view = VIEW

    def members(self, row):
        if "strand" in row:                                           # their meshes are drawn from points in metres: the scale is how thick they are
            L = np.random.default_rng([self.world_seed, 3, row["id"]]).uniform(*row["length_range"], row["count"])
            return {"length": L, "scale": L / np.mean(row["length_range"]), "variant": np.arange(row["count"])}     # variant: which of its kind it is, so its row of points (SHAPES)
        return {}


# ------------------------------------------------------------------------------------------------------------------ lanternfish: what they do all day

class Loiter(LF.Habit):
    """Hangs a while near its own kind, nose up or nose down, then another place a few lengths on."""

    def __init__(self, group, metres):
        self.group, self.metres = group, metres

    def kin(self, life, i):
        """Those of its own group, but for itself."""
        k = np.flatnonzero(self.group == self.group[i])
        return k[k != i]

    def near(self, life, i, u):
        """A free place a few lengths off, not far from the others."""
        L, kin = life.L[i], self.kin(life, i)
        mid = life.X[kin].mean(0) if len(kin) else life.X[i]
        for _ in range(6):
            d = life.rng.normal(size=3) * (1, .55, 1)
            p = life.X[i] + d / np.linalg.norm(d) * L * life.draw(u["hop"])
            off = p - mid
            far = np.linalg.norm(off * (1, 1.6, 1))
            if far > self.metres:                                     # strayed: back among them
                p = mid + off / far * self.metres * life.rng.uniform(.3, .9)
            p[1] = min(max(p[1], life.band[i, 0]), life.band[i, 1])
            others = life.spot[kin]
            if len(kin) and np.min(np.linalg.norm(others - p, axis=1)) < 1.3 * L:
                continue
            if life.room_at(i, p[None])[0] > .8 * L and life.way(i, p):
                return p
        return None

    def begin(self, life, i, u):
        p = self.near(life, i, u)
        if p is None:
            return False
        life.go_to(i, p, pace=1.0 if np.linalg.norm(p - life.X[i]) < 6 * life.L[i] else 1.6)
        life.mem[i].update(till=life.t + life.draw(u["for_s"]), tilt=math.radians(life.draw(u["tilt_deg"])) * (1 if life.rng.uniform() < u["nose_up"] else -1))
        return True

    def go(self, life, i, u, dt):
        if life.there(i):
            life.pitch[i] = life.mem[i]["tilt"]
        return life.t < life.mem[i]["till"] and life.blocked[i] < 3.0


class Dart(Loiter):
    """Tips level and is suddenly elsewhere."""

    def begin(self, life, i, u):
        p = self.near(life, i, u)
        if p is None:
            return False
        life.go_to(i, p, pace=u["pace"], slack=1.5)
        life.note("darts", i)
        return True

    def go(self, life, i, u, dt):
        return not (life.there(i) or life.gave_up(i, u))


class Shift(Loiter):
    """One makes off for another place some way on; those of its group that are near see it go, and go too, each a moment later."""

    def begin(self, life, i, u):
        lo, hi = life.box[life.room[i], :6][[0, 4]], life.box[life.room[i], :6][[1, 5]]
        for _ in range(8):
            a, r = life.rng.uniform(0, 2 * math.pi), life.L[i] * life.draw(u["hop"])
            p = life.X[i] + r * np.array([math.cos(a), .25 * life.rng.normal(), math.sin(a)])
            p[1] = min(max(p[1], life.band[i, 0]), life.band[i, 1])
            if (p[[0, 2]] > lo + .3).all() and (p[[0, 2]] < hi - .3).all() and life.room_at(i, p[None])[0] > life.L[i] and life.way(i, p):
                break
        else:
            return False
        way = p - life.X[i]
        life.go_to(i, p, pace=u["pace"])
        for j in self.kin(life, i):
            if np.linalg.norm(life.X[j] - life.X[i]) < 2.5 * self.metres and life.asked[j] is None:
                self.lead[j] = way + life.rng.normal(size=3) * life.L[j] * (1.5, .6, 1.5)
                life.asked[j] = "follow"
                life.later[j, [q.name for q in life.urges[life.kind[j]]].index("follow")] = life.t + life.rng.uniform(.3, 2.5)
        life.note("shifts", i)
        return True

    def go(self, life, i, u, dt):
        return not (life.there(i) or life.gave_up(i, u))


class Follow(Shift):
    def begin(self, life, i, u):
        p = life.X[i] + self.lead[i]
        p[1] = min(max(p[1], life.band[i, 0]), life.band[i, 1])
        if not (life.room_at(i, p[None])[0] > .8 * life.L[i] and life.way(i, p)):
            life.asked[i] = None
            return False
        life.go_to(i, p, pace=u["pace"] * life.rng.uniform(.8, 1.2))
        return True


# ------------------------------------------------------------------------------------------------------------------ the world

class World(base.World):
    Cast = Cast

    def build(self):
        sc, cast, rng = self.scene, self.cast, self.rng
        row = cast.by_name
        reg = sc["region"]
        self.half_x, self.yband, self.zfar, self.face = float(reg["x"]), reg["y"], float(reg["z"][0]), float(sc["glass"]["sea_face"])
        self.water = flow.Flow(sc["water"], self.seed)
        # ---- who
        self.s_ang, self.s_comb, self.s_lan = cast.slots("angler"), cast.slots("comb"), cast.slots("lanternfish")
        self.strand_rows = [row["nanomia"], row["rope"]]
        self.s_str = [cast.slots("nanomia"), cast.slots("rope")]
        nA, nC, nL = row["angler"]["count"], row["comb"]["count"], row["lanternfish"]["count"]
        # ---- anglerfish and comb jellies: one set of pieces, one swim
        owner = np.concatenate([np.repeat(np.arange(nA), AN.PER), nA + np.repeat(np.arange(nC), CB.PER)])
        self.p = W.Pieces(owner)
        self.A = AN.Anglers(self.p, 0, 0, cast.length[self.s_ang], row["angler"], rng)
        self.C = CB.Combs(self.p, nA * AN.PER, nA, cast.length[self.s_comb], row["comb"], self.yband, self.zfar + .5, rng)
        self.ball = np.concatenate([.16 * cast.length[self.s_ang] / AN.FULL, .34 * cast.length[self.s_comb]])            # each as a ball, for what a string meets
        X = self._deal(np.concatenate([cast.length[self.s_ang], cast.length[self.s_comb]]) * .6)
        X[:nA, 1] = self.A.N[:, AN.HOME]
        R = np.concatenate([self.A.turned(rng, nA), self.C.lies()])
        self.swim = W.Swim(self.p, X, R, sink=np.concatenate([self.A.sink, np.zeros(nC)]))
        self.swim.start(self.water.velocity(X, 0.0))
        self.A.N[:, AN.PITCH] = np.arcsin(np.clip(-R[:nA, 1, 2], -1, 1))
        # ---- the strings
        self.S = ST.Strands(self.strand_rows, np.concatenate([cast.length[s] for s in self.s_str]), self.yband, self.zfar, self.half_x, rng)
        # ---- what there is to meet: the glass and the sphere's gear; for the lanternfish their own water too, and everybody else
        gear = [{**{k: v for k, v in g.items() if k in ("form", "from", "to", "radius", "at", "half")}, "room": 0} for g in sc["set"]]
        sea = [{"box": [None, None, None, None, None, self.face]}]
        self.still, self.sea = SO.make(sea, gear), SO.make(sea, gear, moving=self.S.capsules)
        own = row["lanternfish"]["range"]
        self.lit = SO.make([{"box": [-own["x"], own["x"], own["y"][0], own["y"][1], *own["z"]]}], gear, moving=self.S.capsules + nC + 2 * nA)
        for s in (self.sea, self.lit):
            s.m_room[:] = 0
            s.m_r[:self.S.capsules] = self.S.radii
        self.lit.m_r[self.S.capsules:] = np.concatenate([.30 * cast.length[self.s_comb], .15 * cast.length[self.s_ang] / AN.FULL, .05 * cast.length[self.s_ang] / AN.FULL])
        lo = np.min([np.minimum(g["from"], g["to"]) - np.array(g["radius"]) if g["form"] == "capsule" else np.subtract(g["at"], g["half"]) for g in gear], 0)
        hi = np.max([np.maximum(g["from"], g["to"]) + np.array(g["radius"]) if g["form"] == "capsule" else np.add(g["at"], g["half"]) for g in gear], 0)
        self.gear = np.array([lo - .03, hi + .03])
        self.touching = SO.Touch(self.p, 0, np.concatenate([self.A.half, self.C.half]), np.concatenate([self.A.tall, self.C.tall]), stiff=30.0, rub=.1)
        self.back = np.zeros((nA + nC, 3))
        # ---- lanternfish
        r = row["lanternfish"]
        self.group = np.arange(nL) % max(r["groups"], 1)
        lead = {}
        habits = {"loiter": Loiter(self.group, r["group_m"]), "dart": Dart(self.group, r["group_m"]), "shift": Shift(self.group, r["group_m"]), "follow": Follow(self.group, r["group_m"])}
        habits["shift"].lead = habits["follow"].lead = lead
        others = {"name": "angler", "count": nA, "rank": row["angler"]["rank"], "keeps": {"moves": "cruise", "girth": .26}, "urges": {}}
        self.life = LF.Life([r, others], np.concatenate([cast.length[self.s_lan], cast.length[self.s_ang]]), self.lit, seed=self.seed, night=self.night, habits=habits)
        P = np.zeros((nL, 3))
        for g in range(r["groups"]):
            for _ in range(200):
                mid = np.array([rng.uniform(-.8, .8) * own["x"], rng.uniform(.6 * own["y"][0], .6 * own["y"][1]), rng.uniform(own["z"][0] + .6, -.9)])
                if np.min(np.linalg.norm(X[:nA] - mid, axis=1), initial=9.0) > .8:
                    break
            who = np.flatnonzero(self.group == g)
            for i in who:
                for _ in range(60):
                    P[i] = mid + rng.normal(size=3) * r["group_m"] * (.5, .3, .5)
                    if SO.nearest_many(P[i][None], np.zeros(1, np.int64), self.still)[0][0] > .12 and all(np.linalg.norm(P[i] - P[j]) > .12 for j in who[who < i]):
                        break
        P[:, 1] = np.clip(P[:, 1], own["y"][0] + .1, own["y"][1] - .1)
        yaw = rng.uniform(-math.pi, math.pi, nL)
        self.F = FN.Bodies([r], cast.length[self.s_lan], P, yaw, self.seed)
        self.brush = SO.Touch(self.F.p, 0, self.F.half, self.F.tall)
        self.life.begin(np.concatenate([self.F.X, self.swim.X[:nA]]), np.concatenate([yaw, np.zeros(nA)]))
        self._told = np.zeros(9, np.int64)
        self._capsules()

    def _deal(self, r) -> np.ndarray:
        """Free places all over the region: clear of each other, the glass and the gear."""
        rng, out = self.rng, np.zeros((len(r), 3))
        S = SO.make([{"box": [None] * 5 + [self.face]}], [{**{k: v for k, v in g.items() if k in ("form", "from", "to", "radius", "at", "half")}, "room": 0} for g in self.scene["set"]])
        for i in range(len(r)):
            for _ in range(200):
                p = np.array([rng.uniform(-self.half_x, self.half_x), rng.uniform(.8 * self.yband[0], .8 * self.yband[1]), rng.uniform(self.zfar + .3, self.face - .1)])
                if SO.nearest_many(p[None], np.zeros(1, np.int64), S)[0][0] > r[i] + .05 and (i == 0 or np.min(np.linalg.norm(out[:i] - p, axis=1) - r[:i]) > r[i] + .1):
                    break
            out[i] = p
        return out

    def _capsules(self):
        """Where the strings, the comb jellies and the anglerfish are now, for whoever feels them."""
        m = self.S.capsules
        self.S.tell(self.sea, 0)
        L = self.lit
        L.m_a[:m], L.m_b[:m], L.m_v[:m] = self.sea.m_a[:m], self.sea.m_b[:m], self.sea.m_v[:m]
        nA, nC, X, tail, v = self.A.n, self.C.n, self.swim.X, self.swim.R[:, :, 2], self.swim.xi[:, :3]
        c, a = slice(m, m + nC), slice(m + nC, m + nC + nA)
        L.m_a[c], L.m_b[c], L.m_v[c] = X[nA:] - .2 * self.C.L[:, None] * tail[nA:], X[nA:] + .2 * self.C.L[:, None] * tail[nA:], v[nA:]
        s = self.A.N[:, AN.SCALE][:, None]
        L.m_a[a], L.m_b[a], L.m_v[a] = X[:nA] - .05 * s * tail[:nA], X[:nA] + .03 * s * tail[:nA], v[:nA]
        a = slice(m + nC + nA, m + nC + 2 * nA)
        L.m_a[a], L.m_b[a], L.m_v[a] = X[:nA] + .12 * s * tail[:nA], X[:nA] + .36 * s * tail[:nA], v[:nA]

    # ------------------------------------------------------------------------------------------------ a tick

    def live(self):
        dt, t, sw, p, nA = self.dt, self.t, self.swim, self.p, self.A.n
        self._capsules()
        # ---- the anglerfish and the comb jellies
        flow_ = self.water.velocity(np.concatenate([sw.X, self.F.X]), t)      # the water at each body: its eddies are metres wide
        w, flow_ = flow_[:len(sw.X)][p.owner], flow_[len(sw.X):]
        self.A.live(dt, t, sw, w, self.sea, 0, self.F.X, self.zfar + 1.0, self.face)
        push = self.touching.press(sw, self.sea, dt)
        push[p.first + 2] += self.back                                       # what the strings gave them
        first = p.first[nA:]
        felt = np.add.reduceat(push, first)[:len(first)] if len(first) else np.zeros((0, 3))
        if len(first):
            felt[-1] = push[first[-1]:].sum(0)
        size = np.linalg.norm(felt, axis=1)
        self.C.live(dt, sw, size > 2e-5, felt / np.maximum(size, 1e-12)[:, None], push)
        self.A.forces(sw, push)
        sw.step(dt, water=lambda x: w, push=push)
        self.A.after(dt, sw, w)
        # ---- the strings
        self.S.live(dt, t, self.water.F, self.still, 0, np.column_stack([sw.X, self.ball]), sw.xi[:, :3], self.back, self.gear, self.face)
        # ---- the lanternfish
        f, li, nL = self.F, self.life, self.F.n
        li.step(dt, np.concatenate([f.X, sw.X[:nA]]), np.concatenate([f.fwd, -sw.R[:nA, :, 2]]), np.concatenate([f.vel, sw.xi[:nA, :3]]), np.concatenate([flow_, np.zeros((nA, 3))]))
        f.want[:], f.face[:], f.tip[:], f.stay[:], f.still[:], f.folded[:], f.spread[:] = (a[:nL] for a in (li.want, li.head, li.tip, li.stay, li.still, li.folded, li.show))
        f.urgent[:] = np.maximum(li.alarm, np.where(li.go > .8 * li.fastest, .8, 0.0))[:nL]
        for _ in range(2):
            f.step(dt / 2, flow_, self.brush.press(f.swim, self.lit, dt / 2))
        for i in np.flatnonzero(self.A.N[:, AN.LUNGED] >= 0):
            self.life.startle(int(self.A.N[i, AN.LUNGED]), sw.X[i], 1.0, after_s=.03, by=nL + int(i))
        self._round()
        self._news()

    def _round(self):
        """What the current has carried out at one side of the region comes in at the other, if there is room for it there."""
        X, nA, W2 = self.swim.X, self.A.n, 2 * self.half_x
        for i in np.flatnonzero(np.abs(X[:, 0]) > self.half_x):
            x = X[i].copy()
            x[0] -= math.copysign(W2, x[0])
            if np.min(np.linalg.norm(np.delete(X, i, 0) - x, axis=1), initial=9.0) > .7:
                X[i] = x
                self.teleported[(self.s_ang.start + i) if i < nA else (self.s_comb.start + i - nA)] = True
        S = self.S
        for c in range(S.n):
            P, slots = S.points(c), self.s_str[S.kind[c]]
            lo, hi = P[:, 0].min(), P[:, 0].max()
            by = 0.0
            if lo > self.half_x:
                by = -self.half_x - hi - .1
            elif hi < -self.half_x - .5:
                by = self.half_x - .4 - lo
            if by:
                P[:, 0] += by
                self.teleported[slots.start + c - int(np.flatnonzero(S.kind == S.kind[c])[0])] = True

    def _news(self):
        now = np.concatenate([self.A.news, self.C.news, self.S.news])
        for q in np.flatnonzero(now - self._told):
            for _ in range(int(now[q] - self._told[q])):
                self.note(("angler_rests", "angler_flicks", "angler_yawns", "angler_snaps", "comb_shrinks", "comb_stops", "string_stops", "string_swims", "nanomia_bolts")[q], quiet=q != 3)
        self._told = now
        for _, what, i in self.life.news():
            self.note("lanternfish_" + what.replace(" ", "_"), self.s_lan.start + i, quiet=True)
        self.touched_by(self.touching)
        self.touched_by(self.brush)

    # ------------------------------------------------------------------------------------------------ what it tells

    def write(self, records):
        sw, nA = self.swim, self.A.n
        base.write_bodies(records["angler"], sw.X[:nA], sw.R[:nA], **self.A.record())
        base.write_bodies(records["comb"], sw.X[nA:], sw.R[nA:], **self.C.record())
        for k, name in enumerate(("nanomia", "rope")):
            who = np.flatnonzero(self.S.kind == k)
            base.write_bodies(records[name], self.S.P[self.S.first[who]], self.S.R[who], **self.S.record(who))
        base.write_bodies(records["lanternfish"], self.F.X, self.F.R, **self.F.state())

    def shapes(self):
        S, rows = self.S, []
        small = np.zeros((WIDTH, 4), np.float32)
        for c in range(S.n):
            P, k = S.points(c), S.kind[c]
            n, m = len(P), int(S.K[k, ST.BELLS])
            q = np.empty((n, 4), np.float32)
            d = 100 * (P - P[0])
            q[:, 0], q[:, 1], q[:, 2], q[:, 3] = -d[:, 2], d[:, 0], d[:, 1], 100 * S.N[c, ST.SPREAD]
            own = 0.0 if S.N[c, ST.MODE] == ST.BOLT else .381966
            ph = (S.N[c, ST.PULSE] + own * np.arange(m)) % 1.0
            q[:m, 3] = 100 * S.N[c, ST.THRUST] * np.where(ph < .55, np.sin(np.pi * ph / .55), 0)
            at = c - int(np.flatnonzero(S.kind == k)[0])
            if k == 1:
                rows.append((at, SH.JUMPED if self.teleported[self.s_str[1].start + at] else 0, None, q))
            else:
                small[at * n:(at + 1) * n] = q
        if (S.kind == 0).any():
            rows.append((2, 0, None, small))
        return rows, WIDTH

    def doing(self):
        A, C, S, out = self.A.N, self.C.N, self.S.N, {}
        for i in range(self.A.n):
            out[self.s_ang.start + i] = "yawns" if A[i, AN.YAWN_LEFT] > 0 else "rests" if A[i, AN.HANG_LEFT] > 0 else "turns" if abs(A[i, AN.YAWING]) > .07 else "sculls"
        for i in range(self.C.n):
            out[self.s_comb.start + i] = "shrinks" if C[i, CB.SHOCK] > 0 else "leaves" if C[i, CB.LEAVE] > 0 else "hangs" if C[i, CB.STOP_LEFT] > 0 else "glides"
        for c in range(self.S.n):
            k = self.S.kind[c]
            out[self.s_str[k].start + c - int(np.flatnonzero(self.S.kind == k)[0])] = ("fishes" if k == 0 else "drifts", "swims", "bolts")[int(S[c, ST.MODE])]
        for i, d in enumerate(self.life.does[:self.F.n]):
            if d:
                out[self.s_lan.start + i] = d.name
        return out

    def stats(self):
        return {"deepest": {"sea": self.touching.deepest.max(initial=0), "lanternfish": self.brush.deepest.max(initial=0), "strings": self.S.deepest.max(initial=0)},
                "depths": np.round(self.swim.X[:self.A.n, 1], 2)}

    def bodies(self):
        """For the counter: a rope as a row of places along it, one every 30 cm, for it is never in a window whole."""
        b = super().bodies()
        keep = b.kind != "rope"
        slot, kind, X, half, do = [b.slot[keep]], [b.kind[keep]], [b.X[keep]], [b.half[keep]], [b.doing[keep]]
        for at, c in enumerate(np.flatnonzero(self.S.kind == 1)):
            P = self.S.points(c)[::8]
            slot.append(10000 * (at + 1) + np.arange(len(P))), kind.append(np.full(len(P), "rope", object)), X.append(P), half.append(np.full(len(P), .05))
            do.append(np.full(len(P), "", object))
        return base.Bodies(*(np.concatenate(v) for v in (slot, kind, X, half, do)))

    def ask(self, species, what):
        if species == "angler":
            return self.A.ask(what)
        if species == "comb":
            return self.C.ask(what)
        if species in ("nanomia", "rope"):
            return self.S.ask(("nanomia", "rope").index(species), what)
        return self.life.event(what if species == "all" else f"{species}_{what}")

    def set_night(self, level):
        super().set_night(level)
        self.life.set_night(self.night)

    def surge(self):
        return self.water.params(self.t, self.sent_at)

    def __setstate__(self, state):
        """Brought back by tools/kept.py: arrays that are views of others are views again."""
        self.__dict__.update(state)
        f = self.F
        f.X, f.R, f.xi = f.swim.X, f.swim.R, f.swim.xi
        f.want, f.face, f.tip, f.urgent, f.stay, f.coast, f.still, f.spread, f.folded = f.asked
        f.fwd, f.vel = f.now.fwd, f.now.vel
        f.turn_ask, f.go_ask, f.tip_ask = f.now.turn_ask, f.now.go_ask, f.now.tip_ask
        li = self.life
        li.hang, li.stay, li.tank = li.flags[:, 0], li.flags[:, 1], li.room
