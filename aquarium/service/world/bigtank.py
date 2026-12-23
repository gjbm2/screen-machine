"""The big tank's world: a few large animals, each steering itself, and a programme that sends one to the glass now and then
(aquarium/handover/big-tank.md). Written to the scene switch's interface (docs/AQUARIUM_NEW_SCENE.md, section 3): World and Cast.

Frame: the scene's, at scale 1.0, so room metres: glass at z = 0, water at z < 0, x along the wall, y = 0 the TVs' middle.
An animal is an object of its species' `controller` class with pos, A (body axes as columns: right, up, tail), heave, bl, do,
step(dt), tell(do, arg), busy() and record() (aquarium/tools/bigtank_behave.py is the pattern).
"""
from __future__ import annotations

import importlib
import json
from pathlib import Path

import numpy as np

from aquarium.service import protocol as P

SCENE = Path(__file__).resolve().parents[2] / "scene" / "big-tank.json"
DT = 1 / 60
EVENTS = ("manta_sweep", "manta_climb", "manta_bank")                 # "<species>_<what it does>"


class Cast:
    def __init__(self, seed: int, path: Path = SCENE):
        scene = json.loads(Path(path).read_text())
        self.tank, self.species = scene["tank"], sorted(scene["species"], key=lambda s: s["id"])
        self.by_name = {s["name"]: s for s in self.species}
        self.first, n = {}, 0
        for s in self.species:
            if s["count"] > s["capacity"]:
                raise ValueError(f"{s['name']}: count {s['count']} is over its capacity {s['capacity']}")
            self.first[s["id"]] = n
            n += s["count"]
        self.n = n
        self.seed = np.random.default_rng([seed, 1]).integers(1, 2**32, n, dtype=np.uint32)

    def rows(self):
        """(slot, species, its place in the species)"""
        return [(self.first[s["id"]] + k, s, k) for s in self.species for k in range(s["count"])]

    def roster(self) -> np.ndarray:
        r = np.zeros(self.n, P.ROST)
        for slot, s, k in self.rows():
            r[slot] = (slot, s["id"], s["variant"][k], s["length"][k], (255, 255, 255, 255), self.seed[slot])
        return r

    def control_list(self) -> list[dict]:
        return [{k: s[k] for k in ("id", "name", "mesh", "capacity", "wpo_cm")} for s in self.species]


def quat(A: np.ndarray) -> np.ndarray:
    """Body axes (columns right, up, tail; scene frame) -> x y z w in Unreal's frame, as protocol.unreal_quat gives for yaw, pitch, roll."""
    m = P.C @ np.stack([-A[:, 2], A[:, 0], A[:, 1]], 1)            # Unreal's forward, right, up
    t = m[0, 0] + m[1, 1] + m[2, 2]
    if t > 0:
        s = np.sqrt(t + 1) * 2
        q = np.array([(m[2, 1] - m[1, 2]) / s, (m[0, 2] - m[2, 0]) / s, (m[1, 0] - m[0, 1]) / s, s / 4])
    else:
        i = int(np.argmax(np.diag(m)))
        j, k = (i + 1) % 3, (i + 2) % 3
        s = np.sqrt(max(m[i, i] - m[j, j] - m[k, k] + 1, 1e-12)) * 2
        q = np.empty(4)
        q[i], q[j], q[k], q[3] = s / 4, (m[j, i] + m[i, j]) / s, (m[k, i] + m[i, k]) / s, (m[k, j] - m[j, k]) / s
    return q if q[3] >= 0 else -q


class World:
    dt = DT

    def __init__(self, scene_dir=None, seed: int = 0, views: list[dict] | None = None, night: float = 0.0, scene: Path = SCENE):
        self.cast = Cast(seed, scene)
        self.rng = np.random.default_rng([seed, 2])
        self.tank = self.cast.tank
        views = views or [{"ll": [-.825, -.464, 0], "lr": [.825, -.464, 0], "ul": [-.825, .464, 0]}]        # one plain 75-inch pane
        self.windows = sorted((v["ll"][0] + v["lr"][0]) / 2 for v in views)
        self.tick, self.t, self.night = 0, 0.0, float(night)
        self.animals, self.kind, self.next, self.history = [], [], {}, []
        self.teleported = np.ones(self.cast.n, bool)
        for slot, s, k in self.cast.rows():
            module, cls = s["controller"].split(":")
            make = getattr(importlib.import_module(f"aquarium.tools.{module}"), cls)
            a = self.rng.uniform(0, 2 * np.pi)                    # somewhere on its laps, heading along them
            sense = s["sense"][k]
            half, back = self.tank["half_length"] - 1, self.tank["back"] / 2
            pos = (half * .85 * np.cos(a), s["level"][k], -back - .5 * back * np.sin(a))
            yaw = np.arctan2(-sense * np.sin(a) * half, -sense * np.cos(a) * back * .5)
            self.animals.append(make(pos, yaw, s["length"][k] * 1.89 if s["name"] == "manta" else s["length"][k], sense, s["level"][k],
                                     s["speed"][k], s["variants"][s["variant"][k]]))
            self.kind.append(s)
            self.next[slot] = self.rng.uniform(8, s["act"]["gap_s"][0])     # the first visit to the glass comes soon
        for _ in range(30):
            self._move()

    # ------------------------------------------------------------------------------------------------ the programme

    def _ask(self, i: int, do: str) -> bool:
        a = self.animals[i]
        if a.busy():
            return False
        if do == "sweep":                                         # along the glass, towards the side it is not on
            a.tell("sweep", 1 if a.pos[0] < 0 else -1)
        elif do in ("climb", "bank"):
            a.tell(do, float(self.rng.choice(self.windows)))
        else:
            a.tell(do)
        self.history.append((round(self.t, 1), f"{self.kind[i]['name']}_{do}", i))
        return True

    def _programme(self) -> None:
        at_glass = sum(a.busy() for a in self.animals)
        for i, a in enumerate(self.animals):
            if self.t < self.next[i] or a.busy():
                continue
            if at_glass:                                          # one at the glass at a time: the next waits a little
                self.next[i] = self.t + self.rng.uniform(6, 15)
                continue
            act = self.kind[i]["act"]
            names = list(act["do"])
            if self._ask(i, str(self.rng.choice(names, p=np.array([act["do"][k] for k in names]) / sum(act["do"].values())))):
                at_glass += 1
                self.next[i] = self.t + self.rng.uniform(*act["gap_s"])
        # two that lap at one level move apart before they meet
        for i, a in enumerate(self.animals):
            for b in self.animals[i + 1:]:
                if a.do == b.do == "lap" and np.linalg.norm(a.pos - b.pos) < 3.5 and abs(a.level - b.level) < .9:
                    low, high = (a, b) if a.level <= b.level else (b, a)
                    low.level, high.level = max(low.level - .15, -.6), min(high.level + .15, 1.6)

    def _move(self) -> None:
        for a in self.animals:
            a.step(DT)

    # ------------------------------------------------------------------------------------------------ the interface

    def step(self) -> None:
        self.tick += 1
        self.t = self.tick * DT
        if self.tick % 30 == 0:
            self._programme()
        self._move()

    def event(self, name: str) -> bool:
        """`<species>_<what>`: the first free animal of that species does it now."""
        if name not in EVENTS:
            raise ValueError(f"no event {name!r}: one of {', '.join(EVENTS)}")
        species, do = name.split("_", 1)
        return any(self._ask(i, do) for i, s in enumerate(self.kind) if s["name"] == species and not self.animals[i].busy())

    def set_night(self, level: float) -> None:
        self.night = float(level)

    def message(self, seq: int, time: float, epoch: int = 1) -> bytes:
        rec = np.zeros(self.cast.n, P.REC)
        for i, a in enumerate(self.animals):
            r = a.record()
            rec[i]["p"] = P.unreal_pos(a.pos + a.A[:, 1] * a.heave)
            rec[i]["q"] = np.rint(quat(a.A) * 32767)
            rec[i]["phase"], rec[i]["pect"] = (int(r.get(k, 0.0) % 1.0 * 65536) & 0xFFFF for k in ("phase", "pect"))
            rec[i]["amp"], rec[i]["pamp"] = (int(round(min(max(r.get(k, 0.0), 0.0), 1.0) * 255)) for k in ("amp", "pamp"))
            rec[i]["bend"] = int(round(min(max(r.get("bend", 0.0), -1.0), 1.0) * 127))
            rec[i]["speed"] = int(round(min(max(a.speed, 0.0), 65.0) * 1000))
            rec[i]["flags"] = P.TELEPORT if self.teleported[i] else 0
        self.teleported[:] = False
        first = self.cast.first
        groups = [(s["id"], first[s["id"]], rec[first[s["id"]]:first[s["id"]] + s["count"]]) for s in self.cast.species]
        return P.pack_state(groups, (0.0,) * 8, seq=seq, time=time, epoch=epoch)

    def report(self) -> dict:
        return {"active": self.cast.n, "on": [f"{s['name']}_{a.do}" for a, s in zip(self.animals, self.kind) if a.do != "lap"],
                "night": self.night, "events": self.history[-5:], "next_s": {str(k): round(v - self.t) for k, v in self.next.items()}}
