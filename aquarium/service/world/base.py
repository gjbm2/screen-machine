"""What every scene's world does that is not about its own animals (aquarium/handover/platform/base.md has the interface and an example).

    class Cast(base.Cast):
        view = "cichlid"                         # aquarium/scene/cichlid.json
    class World(base.World):
        Cast = Cast
        def build(self): ...                     # its set, bodies, minds
        def live(self): ...                      # one tick: its own order, its own substeps
        def write(self, records): ...            # its bodies into the ready arrays: write_bodies()
        def ask(self, species, what): ...        # an event

Here: the scene's file, who there is (slots, roster, species), the clock, settling, events, night, settings, the message, the report, the counts.
Not here, on purpose: any step order, any animal, any place. It fits aquarium/service/world/runner.py as that is.

The numbers are read from the repo's own aquarium/scene/<view>.json, by the runner's parent (which makes the Cast from the seed alone) and by its
child (which makes the World) alike. A copy in the published slot is never looked for: parent and child would then disagree about who there is.
"""
from __future__ import annotations

import hashlib
import json
import math
from collections import Counter, namedtuple
from pathlib import Path

import numpy as np
from numba import njit

from aquarium.service import protocol as P

SCENES = Path(__file__).resolve().parents[2] / "scene"
DT = 1 / 60
KEPT = 60                                       # of the history: the last so many
TOUCH = ("nothing", "glass", "back", "end", "surface", "bed", "solid", "stem", "animal")       # the columns of solids.Touch.counts
NEEDS = ("id", "name", "mesh", "count", "capacity", "wpo_cm")        # what every species' row must have

Bodies = namedtuple("Bodies", "slot kind X half doing")              # for the counter: slot (n,), names (n,), metres (n, 3), half its size (n,), words (n,)


def read(view: str) -> dict:
    """A scene's numbers."""
    return json.loads((SCENES / f"{view}.json").read_text())


def events(view: str) -> tuple[str, ...]:
    """The names of what can be asked of a scene, for its record (exhibits/<view>.yaml: `events: module:EVENTS`)."""
    return tuple(read(view).get("events", ()))


# ---------------------------------------------------------------------------------------------------------------- who there is

class Cast:
    view = ""                                   # the scene's name: its file

    def __init__(self, seed: int, scene=None):
        """scene: None, the view's own file; a path; or a dict already read."""
        if scene is None:
            scene = SCENES / f"{self.view}.json"
        text = json.dumps(scene, sort_keys=True) if isinstance(scene, dict) else Path(scene).read_text()
        self.stamp = hashlib.sha1(text.encode()).hexdigest()[:10]     # which numbers these are: report() says it, so the two processes can be compared
        self.scene, self.world_seed = json.loads(text), int(seed)
        self.species = sorted(self.scene["species"], key=lambda s: s.get("id", -1))
        self.by_name = {s.get("name"): s for s in self.species}
        self.first, n = {}, 0
        for s in self.species:
            if lacks := [k for k in NEEDS if k not in s]:
                raise ValueError(f"{self.view}: the species {s.get('name') or s} has no {', '.join(lacks)}")
            if not 0 <= s["count"] <= s["capacity"]:
                raise ValueError(f"{s['name']}: count {s['count']} is over its capacity {s['capacity']}")
            if not 0 <= s.get("extra", 0) <= P.MAX_EXTRA:
                raise ValueError(f"{s['name']}: {s['extra']} extra numbers: {P.MAX_EXTRA} at most")
            self.first[s["id"]] = n
            n += s["count"]
        if len(self.first) < len(self.species) or len(self.by_name) < len(self.species):
            raise ValueError(f"{self.view}: two species have one id or one name")
        self.n = n
        self.seed = np.random.default_rng([seed, 1]).integers(1, 2**32, n, dtype=np.uint32)
        self.kind = np.repeat(np.arange(len(self.species)), [s["count"] for s in self.species])
        self.length, self.scale, self.variant = np.ones(n), np.ones(n), np.zeros(n, int)
        self.tint = np.full((n, 4), 255)
        for s in self.species:
            self._deal(s)

    def _deal(self, s) -> None:
        """Each animal's length, instance scale, look and tint: as members() says, else from the row."""
        at, n, own = self.slots(s["name"]), s["count"], self.members(s)

        def each(name, value):                                        # one for all, or one for each
            if np.ndim(value) and len(value) != n:
                raise ValueError(f"{s['name']}: {len(value)} of `{name}` for {n} animals" + (" (a range is `length_range`)" if name == "length" else ""))
            return value
        if "length" in own:
            self.length[at] = each("length", own["length"])
        elif "length_range" in s:
            self.length[at] = np.random.default_rng([self.world_seed, 3, s["id"]]).uniform(*s["length_range"], n)
        elif "length" in s:
            self.length[at] = each("length", s["length"])
        looks = s.get("variants", 1)
        self.variant[at] = each("variant", own.get("variant", s.get("variant", np.arange(n) % (looks if isinstance(looks, int) else len(looks)))))
        self.scale[at] = each("scale", own.get("scale", self.length[at] * s.get("scale_per_m", 1.0)))
        if "tint" in own:
            self.tint[at] = own["tint"]

    def members(self, row: dict) -> dict:
        """A scene's own: any of `length` (metres), `scale`, `variant`, `tint` of the animals of this row, where the row does not say it."""
        return {}

    def slots(self, name: str) -> slice:
        s = self.by_name[name]
        return slice(self.first[s["id"]], self.first[s["id"]] + s["count"])

    def rows(self) -> list[tuple[int, dict, int]]:
        """(slot, species, its place in the species)"""
        return [(self.first[s["id"]] + k, s, k) for s in self.species for k in range(s["count"])]

    def roster(self) -> np.ndarray:
        r = np.zeros(self.n, P.ROST)
        r["slot"], r["species"] = np.arange(self.n), [self.species[k]["id"] for k in self.kind]
        r["variant"], r["scale"], r["tint"], r["seed"] = self.variant, self.scale, self.tint, self.seed
        return r

    def control_list(self) -> list[dict]:
        return [{k: s[k] for k in ("id", "name", "mesh", "capacity", "wpo_cm", "extra") if k in s} for s in self.species]


# ---------------------------------------------------------------------------------------------------------------- the world

class World:
    dt = DT
    kept = True                         # built once, then read back at every start (saved.py)
    Cast = Cast

    def __init__(self, scene_dir=None, seed: int = 0, views: list[dict] | None = None, night: float = 0.0, scene=None):
        self.scene_dir = Path(scene_dir) if scene_dir else None       # what was made with the level (a rock's shape); never the numbers
        self.cast = self.Cast(seed, scene)
        self.scene, self.seed = self.cast.scene, int(seed)
        self.rng = np.random.default_rng([seed, 2])
        self.views, self.night = list(views or []), _share(night)
        self.events = tuple(self.scene.get("events", ()))
        if self.events and type(self).ask is World.ask:
            raise TypeError(f"{type(self).__name__}: its file has events, so it needs ask(species, what)")
        self._may = self.scene.get("settings", {})
        self.settings = {name: s.get("start", s["least"]) for name, s in self._may.items()}
        self.tick, self.t, self.sent_at = 0, 0.0, 0.0                 # sent_at: the time on the message that is being made
        self.teleported = np.ones(self.cast.n, bool)
        self.records = {s["name"]: np.zeros(s["count"], P.rec_with(s.get("extra", 0))) for s in self.cast.species}
        self._ignored, self._hidden, self._felt = [], 0, []
        self._forget()
        self.build()
        if (water := getattr(self, "water", None)) is not None:       # the runner sets world.water.swell on any scene that has a `water`
            try:
                water.swell = getattr(water, "swell", 1.0)
            except AttributeError:
                raise TypeError(f"{type(self).__name__}.water is a {type(water).__name__}, which cannot be given .swell as the runner does: "
                                "call it something else") from None
        for _ in range(int(self.scene.get("settle", 30))):
            self.step()
        self._forget()                                                # what it took to settle is not the animals' doing
        self._write()                                                 # what write() calls is compiled now, not in the running tank

    def _forget(self) -> None:
        self.counts, self.touches, self.history, self._since = Counter(), Counter(), [], self.t
        for touch, _ in self._felt:                                   # and the worst press of each solids.Touch it has been given (touched_by): settling's is not
            deepest = getattr(touch, "deepest", None)                 # the animals'. In place: the compiled step writes into that very array
            if isinstance(deepest, np.ndarray):
                deepest[...] = 0

    # ------------------------------------------------------------------------------------------------ a scene writes these

    def build(self) -> None:
        raise NotImplementedError

    def live(self) -> None:
        """One tick of `dt` seconds; `t` is the time at its end."""
        raise NotImplementedError

    def write(self, records: dict[str, np.ndarray]) -> None:
        """Every species' bodies into its array of protocol.rec_with(extra): all zero but the flags. It must change nothing in the world: the counter calls it too."""
        raise NotImplementedError

    def ask(self, species: str, what: str) -> bool:
        """An event: whether somebody takes it up."""
        raise NotImplementedError

    def changed(self, name: str, value: float) -> None:
        """A setting has just been changed; `settings` has it already."""

    def doing(self) -> dict[int, str]:
        """slot -> what it is doing, of those worth a word."""
        return {}

    def surge(self) -> tuple:
        return (0.0,) * 8

    def shapes(self) -> list | tuple | None:
        """Rows for aquarium.service.shapes.pack_shapes, or (rows, width) where there may be no row at all to take the width from (bubbles, while
        nobody has dived); None for a scene that never sends any."""
        return None

    def stats(self) -> dict:
        """What else its report says."""
        return {}

    # ------------------------------------------------------------------------------------------------ for a scene to use

    def note(self, what: str, who: int = -1, quiet: bool = False) -> None:
        """Something happened: counted always; kept in the history unless it is an everyday thing."""
        self.counts[what] += 1
        if not quiet:
            self.history.append((round(self.t, 1), what, int(who)))
            del self.history[:-KEPT]

    def touch(self, what: str, n: int = 1) -> None:
        """A body really met something: the glass, a stone, another."""
        if n:
            self.touches[what] += int(n)

    def touched_by(self, touch) -> None:
        """What a solids.Touch has counted since the last tick (its counts only grow): call it once a tick."""
        now = np.asarray(touch.counts).sum(0)
        mine = next((f for f in self._felt if f[0] is touch), None)   # by the thing itself: its id() is another once a world has been kept and brought back
        if mine is None:
            self._felt.append(mine := [touch, np.zeros(len(TOUCH), int)])
        for name, n, was in zip(TOUCH, now, mine[1]):
            self.touch(name, n - was)
        mine[1] = now

    # ------------------------------------------------------------------------------------------------ the runner calls these

    def step(self) -> None:
        self.tick += 1
        self.t = self.tick * self.dt
        self.live()

    def event(self, name: str) -> bool:
        if name not in self.events:
            raise ValueError(f"no event {name!r}: one of {', '.join(self.events) or 'none'}")
        species = max((s for s in self.cast.by_name if name.startswith(s + "_")), key=len, default=None)
        species, what = (species, name[len(species) + 1:]) if species else name.partition("_")[::2]
        done = bool(self.ask(species, what))
        if done:
            self.note("asked_" + name)
        return done

    def set_night(self, level: float) -> None:
        self.night = _share(level)

    def setting(self, name: str, value) -> bool:
        """A viewer's setting. Never a fault: an error here would stop the world, and the next one would be sent the same thing."""
        try:
            value, of = float(value), self._may[name]
            if not math.isfinite(value):
                raise ValueError
        except (KeyError, TypeError, ValueError):
            if name not in self._ignored and len(self._ignored) < 20:
                self._ignored.append(name)
            return False
        if name in self._ignored:
            self._ignored.remove(name)
        value = min(max(value, of["least"]), of["most"])
        if value != self.settings[name]:
            self.settings[name] = value
            self.changed(name, value)
        return True

    def _write(self) -> dict[str, np.ndarray]:
        for s in self.cast.species:
            rec = self.records[s["name"]]
            rec.view(np.uint8)[:] = 0
            rec["flags"] = np.where(self.teleported[self.cast.slots(s["name"])], P.TELEPORT, 0)
        self.write(self.records)
        return self.records

    def message(self, seq: int, time: float, epoch: int = 1) -> bytes:
        self.sent_at = float(time)
        rec, first = self._write(), self.cast.first
        self._hidden = sum(int(np.count_nonzero(r["flags"] & P.HIDDEN)) for r in rec.values())
        out = P.pack_state([(s["id"], first[s["id"]], rec[s["name"]]) for s in self.cast.species], self.surge(), seq=seq, time=time, epoch=epoch)
        if (rows := self.shapes()) is not None:
            from aquarium.service import shapes
            rows, width = rows if isinstance(rows, tuple) else (rows, None)
            out += shapes.pack_shapes(rows, seq=seq, time=time, epoch=epoch, width=width)
        self.teleported[:] = False
        return out

    def species(self) -> list[dict]:
        return self.cast.control_list()

    def touched(self) -> dict[str, float]:
        """Touches per animal-minute since it settled."""
        return {k: round(v * 60 / max((self.t - self._since) * self.cast.n, 1e-9), 4) for k, v in sorted(self.touches.items())}

    def report(self) -> dict:
        names = [s["name"] for s in self.cast.species]
        return plain({"active": self.cast.n - self._hidden, "on": [f"{names[self.cast.kind[i]]}_{do}" for i, do in sorted(self.doing().items())],
                      "night": self.night, "counts": dict(self.counts), "touched": self.touched(), "events": self.history[-5:],
                      "settings": self.settings, "ignored": self._ignored, "numbers": self.cast.stamp, **self.stats()})

    status = report

    def bodies(self) -> Bodies:
        """Every animal that is there now, for the counter and the tests: where it was written, half its length, and what it is doing."""
        rec, do, names = self._write(), self.doing(), [s["name"] for s in self.cast.species]
        p = np.concatenate([np.zeros((0, 3)), *(rec[s]["p"] for s in names)]).astype(float) / 100
        here = np.flatnonzero(np.concatenate([np.zeros(0, int), *(rec[s]["flags"] & P.HIDDEN for s in names)]) == 0)
        return Bodies(here, np.array(names, object)[self.cast.kind[here]], np.stack([p[:, 1], p[:, 2], -p[:, 0]], 1)[here], .5 * self.cast.length[here],
                      np.array([do.get(int(i), "") for i in here], object))


def _share(x) -> float:
    return float(np.clip(x, 0.0, 1.0))


def plain(v):
    """The same in what JSON knows: numpy's numbers as Python's, and None for what is no number (a report that cannot be written would stop the world)."""
    if isinstance(v, dict):
        return {str(k): plain(x) for k, x in v.items()}
    if isinstance(v, (list, tuple, set, np.ndarray)):
        return [plain(x) for x in v]
    if isinstance(v, np.generic):
        v = v.item()
    return None if isinstance(v, float) and not math.isfinite(v) else v if isinstance(v, (str, int, float, bool, type(None))) else str(v)


# ---------------------------------------------------------------------------------------------------------------- bodies on the wire

def write_bodies(rec: np.ndarray, X, R, phase=0.0, amp=0.0, bend=0.0, pect=0.0, pamp=0.0, k=None, x=None) -> None:
    """One species' bodies into its records. X (n, 3): world metres; R (n, 3, 3): each body's axes as columns (right, up, tail), as swim.py has them.
    phase, pect: turns; amp, pamp 0..1; bend, k (n, 3) and x (n, extra) -1..1; one number stands for all. Clipped and rounded here.
    One whose place or axes are no numbers is hidden: a place that is none can take the engine down."""
    n = len(rec)
    X, R = _full(X, (n, 3)), _full(R, (n, 3, 3))
    p, q, turns, shares, b, lost = np.empty((n, 3), np.float32), np.empty((n, 4), np.int16), np.empty((n, 2), np.uint16), np.empty((n, 2), np.uint8), np.empty(n, np.int8), np.zeros(n, bool)
    _bodies(X, R, _full(phase, n), _full(pect, n), _full(amp, n), _full(pamp, n), _full(bend, n), p, q, turns, shares, b, lost)
    rec["p"], rec["q"], rec["phase"], rec["pect"], rec["amp"], rec["pamp"], rec["bend"] = p, q, turns[:, 0], turns[:, 1], shares[:, 0], shares[:, 1], b
    if k is not None:
        rec["k"] = signed(k)
    if x is not None:
        rec["x"] = signed(x)
    if lost.any():
        rec["flags"][lost] |= P.HIDDEN


def signed(v) -> np.ndarray:
    """-1..1 as the record's signed bytes; what is no number is 0."""
    return np.rint(np.clip(np.nan_to_num(np.asarray(v, float)), -1, 1) * 127).astype(np.int8)


def _full(v, shape) -> np.ndarray:
    """An array of its own, always of one kind: a view that may not be written is another type to numba, and would be compiled for in the running tank."""
    return np.array(np.broadcast_to(np.asarray(v, float), shape), order="C")


@njit(cache=True)
def _to(v, least, most, by):
    return np.rint(min(max(v, least), most) * by) if v == v else 0.0


@njit(cache=True)
def _bodies(X, R, phase, pect, amp, pamp, bend, p, q, turns, shares, b, lost):
    m, w = np.empty((3, 3)), np.empty(4)
    for i in range(len(X)):
        fine = True
        for a in range(3):
            fine = fine and np.isfinite(X[i, a]) and np.isfinite(R[i, a, 0]) and np.isfinite(R[i, a, 1]) and np.isfinite(R[i, a, 2])
        if not fine:
            lost[i] = True
            p[i, 0] = p[i, 1] = p[i, 2] = 0.0
            q[i, 0] = q[i, 1] = q[i, 2] = 0
            q[i, 3] = 32767
        else:
            p[i, 0], p[i, 1], p[i, 2] = -100.0 * X[i, 2], 100.0 * X[i, 0], 100.0 * X[i, 1]            # protocol.unreal_pos
            for c, (k, sign) in enumerate(((2, -1.0), (0, 1.0), (1, 1.0))):                          # Unreal's forward, right, up, in Unreal's frame
                m[0, c], m[1, c], m[2, c] = -sign * R[i, 2, k], sign * R[i, 0, k], sign * R[i, 1, k]
            t = m[0, 0] + m[1, 1] + m[2, 2]
            if t > 0:
                s = np.sqrt(t + 1) * 2
                w[0], w[1], w[2], w[3] = (m[2, 1] - m[1, 2]) / s, (m[0, 2] - m[2, 0]) / s, (m[1, 0] - m[0, 1]) / s, s / 4
            else:
                j = 0
                for k in (1, 2):
                    j = k if m[k, k] > m[j, j] else j
                k, l = (j + 1) % 3, (j + 2) % 3
                s = np.sqrt(max(m[j, j] - m[k, k] - m[l, l] + 1, 1e-12)) * 2
                w[j], w[k], w[l], w[3] = s / 4, (m[k, j] + m[j, k]) / s, (m[l, j] + m[j, l]) / s, (m[l, k] - m[k, l]) / s
            sign = 1.0 if w[3] >= 0 else -1.0                                                       # a turn and its negative are one turn: w is never negative
            for a in range(4):
                q[i, a] = np.int16(np.rint(min(max(sign * w[a], -1.0), 1.0) * 32767))
        turns[i, 0] = np.uint16(np.int64((phase[i] % 1.0) * 65536) & 0xFFFF) if np.isfinite(phase[i]) else 0
        turns[i, 1] = np.uint16(np.int64((pect[i] % 1.0) * 65536) & 0xFFFF) if np.isfinite(pect[i]) else 0
        shares[i, 0], shares[i, 1] = np.uint8(_to(amp[i], 0.0, 1.0, 255)), np.uint8(_to(pamp[i], 0.0, 1.0, 255))
        b[i] = np.int8(_to(bend[i], -1.0, 1.0, 127))
