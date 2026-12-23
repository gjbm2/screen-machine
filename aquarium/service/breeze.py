"""The wind over the reef: one value in, the sea's settings and the swell below out.

    breeze = Breeze()
    breeze.follow(0.5) | breeze.follow("auto")      # 0 glassy calm .. 1 steep, peaked waves; or it wanders by itself
    breeze.new_engine()                             # another engine: it has been told nothing
    cvars = breeze.step(now, night)                 # {console variable: value} to send, often {}
    breeze.swell                                    # how much the water below moves, 1 = as at 0.5

A sea builds in half a minute and takes longer to lie down, and the swell under it is slower still. The waves keep their
places meanwhile: only their heights change (SMSea.cpp), so nothing jumps.
"""
from __future__ import annotations

import math
import time

import numpy as np

RISE_S, FALL_S = 8.0, 20.0              # to go two thirds of the way
SWELL_RISE_S, SWELL_FALL_S = 45.0, 90.0
EVERY_S = 0.5                           # between two rounds of settings
AT = (0.0, 0.5, 1.0)
SEA = {"sm.Sea.Wind": ((1.0, 7.0, 11.0), 0.04), "sm.Sea.Fetch": ((4.0, 4.0, 6.0), 0.03),       # at AT, and a change worth telling
       "sm.Sea.Chop": ((0.9, 1.4, 1.6), 0.01), "sm.Sea.Gust": ((0.5, 1.0, 1.15), 0.01)}
SWELL = (0.35, 1.0, 1.6)
NIGHT_CALM = 0.35                       # how much of the wind goes at night when it wanders by itself


def wander(clock: float) -> float:
    """The breeze by itself at a time (s since 1970): mostly 0.15 to 0.45 (3 to 6 m/s), now and then a calm or a lively spell.
    Sines that never line up again, the quickest a quarter of an hour long."""
    x = sum(a * math.sin(2 * math.pi * (clock / (2400.0 * r) % 1.0) + p)
            for a, r, p in ((0.42, 1.0, 0.7), (0.26, 0.618, 2.9), (0.20, 1.759, 4.4), (0.12, 0.387, 1.8)))
    return min(1.0, max(0.0, 0.3 + 0.3 * x + 0.5 * x ** 3))


class Breeze:
    def __init__(self, clock=time.time):
        self.clock = clock
        self.follows: float | str = 0.5          # until a scene says otherwise
        self.level = self.goal(0.0)
        self.swell = float(np.interp(self.level, AT, SWELL))
        self.sent: dict[str, float] = {}
        self.was: float | None = None
        self.next = 0.0

    def follow(self, value) -> None:
        if value != "auto":
            value = float(value)
            if not 0 <= value <= 1:
                raise ValueError(f"the breeze is 0..1 or 'auto', not {value}")
        self.follows = value

    def new_engine(self) -> None:
        self.sent = {}
        self.next = 0.0

    def goal(self, night: float) -> float:
        return wander(self.clock()) * (1 - NIGHT_CALM * night) if self.follows == "auto" else self.follows

    def step(self, now: float, night: float = 0.0, at_once: bool = False) -> dict[str, float]:
        """What the engine is to be told now. at_once: nobody is looking, so go straight there."""
        dt, self.was = 0.0 if self.was is None else max(0.0, now - self.was), now
        to = self.goal(night)
        self.level = to if at_once else _ease(self.level, to, dt, RISE_S, FALL_S)
        below = float(np.interp(self.level, AT, SWELL))
        self.swell = below if at_once else _ease(self.swell, below, dt, SWELL_RISE_S, SWELL_FALL_S)
        if now < self.next and not at_once:
            return {}
        out = {}
        for name, (values, step) in SEA.items():
            v = round(float(np.interp(self.level, AT, values)), 3)
            if name not in self.sent or abs(v - self.sent[name]) >= step:
                out[name] = v
        self.sent |= out
        if out:
            self.next = now + EVERY_S
        return out

    def status(self) -> dict:
        return {"follows": self.follows, "level": round(self.level, 3), "wind_ms": round(float(np.interp(self.level, AT, SEA["sm.Sea.Wind"][0])), 1),
                "swell": round(self.swell, 2)}


def _ease(value: float, to: float, dt: float, rise: float, fall: float) -> float:
    return to + (value - to) * math.exp(-dt / (rise if to > value else fall))
