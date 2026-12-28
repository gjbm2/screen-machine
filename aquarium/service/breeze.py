"""The wind over the reef: one value in, the sea's settings and the swell below out.

    breeze = Breeze()
    breeze.follow(0.5) | breeze.follow("auto")      # 0 glassy calm .. 1 steep, peaked waves; or it wanders by itself
    breeze.new_engine()                             # another engine: it has been told nothing
    cvars = breeze.step(now, night)                 # {console variable: value} to send, often {}
    breeze.swell                                    # how much the water below moves, 1 = as at 0.5

By itself a sea builds in half a minute and takes longer to lie down, and the swell under it is slower still; set by hand it is there in seconds. The waves keep their
places meanwhile: only their heights change (SMSea.cpp), so nothing jumps.
"""
from __future__ import annotations

import math
import time

import numpy as np

RISE_S, FALL_S = 8.0, 20.0              # to go two thirds of the way
SWELL_RISE_S, SWELL_FALL_S = 45.0, 90.0
BY_HAND_S, SWELL_BY_HAND_S = 1.0, 3.0    # somebody is watching for what the slider does
EVERY_S = 0.5                           # between two rounds of settings
AT = (0.0, 0.5, 1.0)
SEA = {"sm.Sea.Wind": ((1.0, 7.0, 11.0), 0.04), "sm.Sea.Fetch": ((4.0, 4.0, 6.0), 0.03),       # at AT, and a change worth telling
       "sm.Sea.Chop": ((0.9, 1.4, 1.6), 0.01), "sm.Sea.Gust": ((0.0, 1.0, 1.15), 0.01)}
SWELL = (0.03, 1.0, 1.6)                # at 0 the water stands still
NIGHT_CALM = 0.35                       # how much of the wind goes at night when it wanders by itself


def settings(level: float, table: dict | None = None) -> tuple[dict[str, float], float]:
    """(the sea's console variables, the swell) at a level. table: a scene's own (its day file's `wind`, as check() has it); None: the reef's."""
    at, sea, swell = (table["at"], {n: table[n] for n in SEA}, table["swell"]) if table else (AT, {n: v for n, (v, _) in SEA.items()}, SWELL)
    return {n: round(float(np.interp(level, at, v)), 3) for n, v in sea.items()}, float(np.interp(level, at, swell))


def check(table: dict) -> dict:
    """A scene's own wind: `at` (levels 0..1, rising) and, at each, every one of SEA's settings and the swell. Every one: the next scene is told
    the same four again, so nothing of this one's stays behind."""
    if set(table) != {"at", "swell", *SEA}:
        raise ValueError(f"a scene's wind has at, swell and {', '.join(SEA)}; this one has {sorted(table)}")
    at = [float(x) for x in table["at"]]
    if at[0] != 0.0 or at[-1] != 1.0 or any(b <= a for a, b in zip(at, at[1:])):
        raise ValueError(f"the wind's `at` goes up from 0 to 1, not {at}")
    if any(len(table[k]) != len(at) for k in table):
        raise ValueError("the wind has a value for every level in `at`")
    return {k: [float(x) for x in v] for k, v in table.items()}


def wander(clock: float) -> float:
    """The breeze by itself at a time (s since 1970): mostly 0.15 to 0.45 (3 to 6 m/s), now and then a calm or a lively spell.

    Real wind changes at two paces and hardly between them (Van der Hoven 1957: gusts of about a minute, then hours to days). The
    gusts are the plug-in's (sm.Sea.Wander); this is the other pace: sines that never line up again, 2.3 to 10.5 hours long. In the
    lagoon of Kaneohe Bay (NOAA station 1612480, three months of 6-minute winds) it blows 4.2 m/s, 0.7 to 8.0 nine times in ten, a
    quarter less at night, and one hour differs from the next by 0.4 m/s, seldom 1.6. This has the same range and about three times
    that pace, so that an evening shows it."""
    x = sum(a * math.sin(2 * math.pi * (clock / (21600.0 * r) % 1.0) + p)
            for a, r, p in ((0.42, 1.0, 0.7), (0.26, 0.618, 2.9), (0.20, 1.759, 4.4), (0.12, 0.387, 1.8)))
    return min(1.0, max(0.0, 0.3 + 0.3 * x + 0.5 * x ** 3))


class Breeze:
    def __init__(self, clock=time.time):
        self.clock = clock
        self.follows: float | str = 0.5          # until a scene says otherwise
        self.table: dict | None = None            # the scene's own sea at each level; None: the reef's
        self.level = self.goal(0.0)
        self.swell = settings(self.level)[1]
        self.sent: dict[str, float] = {}
        self.was: float | None = None
        self.next = 0.0

    def follow(self, value) -> None:
        if value != "auto":
            value = float(value)
            if not 0 <= value <= 1:
                raise ValueError(f"the breeze is 0..1 or 'auto', not {value}")
        self.follows = value

    def scene(self, table: dict | None) -> None:
        """Another scene: its own wind (its day file's `wind`), or None for the reef's. What it is told follows from the next step."""
        self.table = None if table is None else check(table)

    def new_engine(self) -> None:
        self.sent = {}
        self.next = 0.0

    def goal(self, night: float) -> float:
        return wander(self.clock()) * (1 - NIGHT_CALM * night) if self.follows == "auto" else self.follows

    def step(self, now: float, night: float = 0.0, at_once: bool = False) -> dict[str, float]:
        """What the engine is to be told now. at_once: nobody is looking, so go straight there."""
        dt, self.was = 0.0 if self.was is None else max(0.0, now - self.was), now
        to = self.goal(night)
        self.level = to if at_once else _ease(self.level, to, dt, *((RISE_S, FALL_S) if self.follows == "auto" else (BY_HAND_S, BY_HAND_S)))
        sea, below = settings(self.level, self.table)
        self.swell = below if at_once else _ease(self.swell, below, dt, *((SWELL_RISE_S, SWELL_FALL_S) if self.follows == "auto" else (SWELL_BY_HAND_S, SWELL_BY_HAND_S)))
        if now < self.next and not at_once:
            return {}
        out = {name: v for name, v in sea.items() if name not in self.sent or abs(v - self.sent[name]) >= SEA[name][1]}
        self.sent |= out
        if out:
            self.next = now + EVERY_S
        return out

    def status(self) -> dict:
        return {"follows": self.follows, "level": round(self.level, 3), "wind_ms": round(settings(self.level, self.table)[0]["sm.Sea.Wind"], 1),
                "swell": round(self.swell, 2)}


def _ease(value: float, to: float, dt: float, rise: float, fall: float) -> float:
    return to + (value - to) * math.exp(-dt / (rise if to > value else fall))
