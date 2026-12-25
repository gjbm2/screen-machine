"""The sphere's lamps going down now and then: the deep sea's own light (its record's `light:`, in place of a day), the same shape as service/glow.py.

    lamps = Lamps(location)                 # the service makes it; location is not used (there is no day down here)
    lamps.follow("now and then" | "always on")
    lamps.engine(built)                     # another engine: what its level has
    sets = lamps.step(now)                  # {"mpc:DeepSea.Lamps": level}, sent with a ramp of daylight.RAMP_S (2 s); often {}
    level(t)                                # the same clock as a number 0..1 at second t (wall clock, or a world's own seconds for a film), ramps included

In a sphere the pilot puts the lamps out from time to time, to rest them or to see what glows by itself; for a minute or so the water is black and only
the anglerfish's lure and the lanternfish's lights show, and then the lamps come back. A clock of the lamps, not of any animal (aquarium/handover/deep-sea.md,
the owner's choices). Its numbers are `lamps_down` in aquarium/scene/deep-sea.json. Nothing in the world reads it: no animal is told.
The clock runs on the wall's seconds, so that a restart goes on where it was, and every spell is the same wherever it is asked.
"""
from __future__ import annotations

import json
import time
from pathlib import Path

import numpy as np

PATH = "mpc:DeepSea.Lamps"
_N = json.loads((Path(__file__).resolve().parents[2] / "scene" / "deep-sea.json").read_text())["lamps_down"]
FOLLOWS = ("now and then", "always on")


def spell(block: int, seed: int = 0):
    """(start, end) in seconds of the dark spell in this block of the clock, or None."""
    rng = np.random.default_rng([seed, 77, block])
    if rng.uniform() >= _N["chance"]:
        return None
    long = rng.uniform(*_N["for_s"])
    start = block * _N["block_s"] + rng.uniform(0, _N["block_s"] - long - _N["up_s"])
    return start, start + long


def level(t: float, seed: int = 0, follows: str = "now and then") -> float:
    """How bright the lamps are at second t: 1 up, `least` down, with the ramps between."""
    if follows == "always on":
        return 1.0
    s = spell(int(t // _N["block_s"]), seed)
    if s is None:
        return 1.0
    a, b = s
    least, down, up = _N["least"], _N["down_s"], _N["up_s"]
    x = np.clip((t - a) / down, 0, 1) * np.clip(1 - (t - b) / up, 0, 1)
    return float(1 - (1 - least) * x)


def spells(t0: float, t1: float, seed: int = 0) -> list:
    """Every spell that begins between t0 and t1."""
    out = []
    for b in range(int(t0 // _N["block_s"]), int(t1 // _N["block_s"]) + 1):
        s = spell(b, seed)
        if s and t0 <= s[0] < t1:
            out.append(s)
    return out


class Lamps:
    takes = "lamps"                         # the viewer's setting that follow() gets

    def __init__(self, location: dict | None = None, now=time.time):
        self.now, self.follows = now, "now and then"
        self.engine({})

    def follow(self, value) -> None:
        if value not in FOLLOWS:
            raise ValueError(f"the lamps are one of {', '.join(FOLLOWS)}, not {value!r}")
        self.follows = value

    def engine(self, built: dict) -> None:
        self.built = {PATH: 1.0, **built}
        self.sent = dict(self.built)

    def step(self, now: float, at_once: bool = False) -> dict:
        """What the engine is to be told now: the level when it has changed, the ramp is the service's (2 s)."""
        up = level(self.now(), 0, self.follows) > .5
        v = round(self.built[PATH] * (1.0 if up else _N["least"]), 4)
        if v == self.sent[PATH] and not at_once:
            return {}
        self.sent[PATH] = v
        return {PATH: v}

    @property
    def night(self) -> float:
        return 0.0                          # no day down here: the room's light does not change the scene

    def status(self) -> dict:
        t = self.now()
        nxt = next(iter(spells(t, t + 6 * _N["block_s"])), None)
        return {"follows": self.follows, "level": level(t, 0, self.follows), "next_down_in_s": None if nxt is None else round(nxt[0] - t)}
