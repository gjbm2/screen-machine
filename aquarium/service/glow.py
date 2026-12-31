"""The black light over the jellyfish: which colour the lamp has and how strongly they glow, as parameters of MPC_Jellies.

    glow = Glow(location)
    glow.follow("drift") | glow.follow("violet")    # wandering by itself between COLOURS, or held at one of them
    glow.engine(built)                              # another engine: what its level has, by path; it has been told nothing
    sets = glow.step(now)                           # {path: value} to send with a ramp of daylight.RAMP_S, often {}
    glow.night                                      # 0 by day .. 1 when it is dark outside

The same shape as daylight.Day, so the service treats both alike. The colours lie on one line through OKLab, all of the same
lightness, and the lamp goes to and fro along it at one pace: every minute is the same small step to the eye, too small to
see, and nothing gets brighter or darker by it. By day the animals and the specks glow more, so that they show in a bright
room; the water stays black.
"""
from __future__ import annotations

import math
from datetime import datetime

import numpy as np

from .daylight import EVERY_S, sun_outside

LIGHT = 0.58                            # OKLab lightness of the lamp, always: the blue of the owner's picture (0.04, 0.15, 1 linear)
LINE = np.array([                       # hue (degrees) and strength of colour in OKLab, all inside what a screen can show. Past the first is pink, past the last green
    (286, 0.225), (264, 0.225), (257, 0.200), (250, 0.158), (240, 0.129), (230, 0.111), (218, 0.102)])
COLOURS = {"violet": 286.0, "blue-violet": 268.0, "deep-blue": 258.0, "blue-green": 218.0}      # by hue; the owner's picture is 265
LEG_S = 20 * 60.0                       # between the two that are nearest to each other; the others take longer, at the same pace
CHOSEN = 0.04                           # how far along the line one round goes when somebody has picked a colour: a quarter of a minute from end to end
STEP = 0.001                            # along the line, a change worth telling: a twentieth of what an eye can see
DAY = {"mpc:Jellies.Body": 2.2, "mpc:Jellies.Specks": 2.2}      # by day, times the level's own
STEP_DAY = 0.01                         # ... and a change of these worth telling, as a share
DAWN_H, DUSK_H = (-0.5, 1.5), (-1.5, 0.5)       # from sunrise and from sunset, hours: over these the room gets light, and dark

_LAB = np.array([[1, 0.3963377774, 0.2158037573], [1, -0.1055613458, -0.0638541728], [1, -0.0894841775, -1.2914855480]])
_RGB = np.array([[4.0767416621, -3.3077115913, 0.2309699292], [-1.2684380046, 2.6097574011, -0.3413193965], [-0.0041960863, -0.7034186147, 1.7076147010]])


def _oklab(hue):
    h, c = np.radians(hue), np.interp(-np.asarray(hue, float), -LINE[:, 0], LINE[:, 1])
    return np.stack([np.full_like(c, LIGHT), c * np.cos(h), c * np.sin(h)], -1)


_HUES = np.linspace(LINE[0, 0], LINE[-1, 0], 500)
_LONG = np.append(0, np.cumsum(np.linalg.norm(np.diff(_oklab(_HUES), axis=0), axis=1)))         # how far along the line each hue is, as the eye sees it
END = float(_LONG[-1])
AT = {name: float(np.interp(-hue, -_HUES, _LONG)) for name, hue in COLOURS.items()}
PACE = float(np.diff(sorted(AT.values())).min()) / LEG_S


def tint(at: float) -> list[float]:
    """The lamp's colour at a place on the line, linear red green blue."""
    lab = _oklab(np.interp(at, _LONG, _HUES))
    return [round(max(float(c), 0.0), 4) for c in _RGB @ (_LAB @ lab) ** 3]


class Glow:
    takes = "lamp"                      # the viewer's setting that follow() gets

    def __init__(self, location: dict | None = None, now=lambda: datetime.now().astimezone()):
        self.location, self.now = location or {}, now
        self.follows = "drift"
        at = now().timestamp() * PACE % (2 * END)               # from the clock, so that a restart goes on about where it was
        self.at, self.way = (at, 1) if at < END else (2 * END - at, -1)
        self.was: float | None = None
        self.next = 0.0
        self.engine({})

    def follow(self, value) -> None:
        if value != "drift" and value not in AT:
            raise ValueError(f"the lamp is 'drift' or one of {', '.join(AT)}, not {value!r}")
        self.follows = value

    def engine(self, built: dict) -> None:
        """built: what it says of its own."""
        self.built = {**dict.fromkeys(DAY, 1.0), **built}
        self.sent = dict(self.built)
        self.sent_at: float | None = None

    def step(self, now: float, at_once: bool = False) -> dict:
        """What the engine is to be told now. at_once: nobody is looking, so go straight there."""
        dt, self.was = 0.0 if self.was is None else max(0.0, now - self.was), now
        if self.follows == "drift":
            self._drift(PACE * dt)
        if now < self.next and not at_once:
            return {}
        out, there = {}, False
        if self.follows != "drift":
            way = AT[self.follows] - self.at
            there = at_once or abs(way) <= CHOSEN
            self.at += way if there else math.copysign(CHOSEN, way)
        if self.sent_at is None or abs(self.at - self.sent_at) >= STEP or there and self.at != self.sent_at:
            out["mpc:Jellies.Tint"], self.sent_at = tint(self.at), self.at
        day = 1 - self.night
        for path, more in DAY.items():
            v = round(self.built[path] * more ** day, 4)        # even steps to the eye
            if v != self.sent[path] and (at_once or day in (0, 1) or abs(v - self.sent[path]) >= STEP_DAY * self.sent[path]):
                out[path] = v
        self.sent.update(out)
        if out:
            self.next = now + EVERY_S
        return out

    def _drift(self, far: float) -> None:
        self.at += self.way * far
        if not 0 <= self.at <= END:
            self.at, self.way = (min(-self.at, END), 1) if self.at < 0 else (max(2 * END - self.at, 0.0), -1)

    @property
    def night(self) -> float:
        """By the sun outside: the room is what the picture has to stand up to."""
        now = self.now()
        up, down = sun_outside(now, **self.location) if self.location else (6, 18)
        t = now.hour + now.minute / 60 + now.second / 3600
        x = np.interp(t, (up + DAWN_H[0], up + DAWN_H[1]), (0, 1)) * np.interp(t, (down + DUSK_H[0], down + DUSK_H[1]), (1, 0))
        return round(1 - float(x * x * (3 - 2 * x)), 3)

    def status(self) -> dict:
        return {"follows": self.follows, "near": min(AT, key=lambda n: abs(AT[n] - self.at)), "tint": tint(self.at), "night": self.night}
