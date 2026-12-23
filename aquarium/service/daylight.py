"""The time of day on the reef (aquarium/scene/day.yaml): one value in, the engine's light and the animals' night out.

    day = Day(spec, location)
    day.follow(0.2) | day.follow("auto")        # the scene's daylight 0..1, or the clock on the wall
    day.engine(built)                           # another engine: what its level has, by path; it has been told nothing
    sets = day.step(now)                        # {path: value} to send with a ramp of RAMP_S, often {}
    day.night                                   # 0 the animals' day .. 1 their night

A jump runs through the hours between in a few seconds. The clock's own changes go out in steps too small to see: the
sun's direction in particular only now and then, because every shadow is drawn again while it moves.
"""
from __future__ import annotations

import math
from datetime import datetime, timezone

import numpy as np

EVERY_S = 2.0                           # between two rounds of sets
RAMP_S = 2.0
MOST_H = 4.0                            # hours the reef's clock runs in one round, at most
LOWEST = 42.0                           # degrees above level: no sunlight comes in lower than this under water
NOON = 12.0
# a change worth telling, in the path's own units
STEP = {"sun.intensity": 0.3, "sun.color": 0.012, "sun.dir": 0.007, "sky.intensity": 0.008, "exposure.bias": 0.02,
        "mpc.Caustics": 0.02, "mpc.Rays": 0.02}


class Day:
    def __init__(self, spec: dict, location: dict | None = None, now=lambda: datetime.now().astimezone()):
        self.spec, self.location, self.now = spec, location or {}, now
        keys = sorted(spec["keys"], key=lambda k: k["hour"])
        self.hours = [k["hour"] for k in keys]
        self.keys = {n: np.array([k[n] for k in keys], float) for n in keys[0] if n != "hour"}
        self.follows: float | str = 0.7
        self.hour = self.goal()
        self.next = 0.0
        self.engine({})

    def follow(self, value) -> None:
        if value != "auto":
            value = float(value)
            if not 0 <= value <= 1:
                raise ValueError(f"daylight is 0..1 or 'auto', not {value}")
        self.follows = value

    def engine(self, built: dict) -> None:
        self.built = {**self.spec["built"], **built}
        self.sent = dict(self.built)

    def goal(self) -> float:
        if self.follows == "auto":
            return self.on_the_clock(self.now())
        at, hour = zip(*self.spec["slider"])
        return float(np.interp(self.follows, at, hour)) % 24

    def step(self, now: float, at_once: bool = False) -> dict:
        """What the engine is to be told now. at_once: nobody is looking, so go straight there."""
        if now < self.next and not at_once:
            return {}
        way = 12 - (12 - self.goal() + self.hour) % 24          # the shorter way round; from noon to midnight by the evening
        there = at_once or abs(way) <= MOST_H
        self.hour = (self.hour + (way if there else math.copysign(MOST_H, way))) % 24
        exact = there and self.follows != "auto"
        out = {p: v for p, v in self.light(self.hour).items() if v != self.sent[p]
               and (exact or np.abs(np.subtract(v, self.sent[p])).max() >= STEP[p])}
        self.sent.update(out)
        if out:
            self.next = now + EVERY_S
        return out

    @property
    def night(self) -> float:
        return round(self._at("night", self.hour), 3)

    def status(self) -> dict:
        return {"follows": self.follows, "hour": round(self.hour, 2), "night": self.night}

    # ---- hour -> light

    def _at(self, name: str, hour: float):
        v = self.keys[name]
        if v.ndim > 1:
            return np.array([np.interp(hour, self.hours, c, period=24) for c in v.T])
        return float(np.interp(hour, self.hours, v, period=24))

    def light(self, hour: float) -> dict:
        """Every path's value. At noon exactly the level's own."""
        b = self.built
        if hour == NOON:
            return dict(b)
        return {"sun.intensity": round(b["sun.intensity"] * self._at("sun", hour), 4),
                "sun.color": [round(float(v), 4) for v in np.minimum(b["sun.color"] * self._at("color", hour), 1)],
                "sun.dir": self._sun(hour),
                "sky.intensity": round(b["sky.intensity"] * self._at("sky", hour), 4),
                "exposure.bias": round(b["exposure.bias"] + self._at("exposure", hour), 3),
                "mpc.Caustics": round(b["mpc.Caustics"] * self._at("caustics", hour), 3),
                "mpc.Rays": round(b["mpc.Rays"] * self._at("rays", hour), 3)}

    def _sun(self, hour: float) -> list[float]:
        """Towards the sun or the moon as it stands under water, world frame."""
        x, y, z = self.built["sun.dir"]
        round_, up = math.degrees(math.atan2(x, -z)), math.degrees(math.atan2(y, math.hypot(x, z)))
        a = math.radians(round_ + self._at("turn", hour))
        e = math.radians(min(max(up + self._at("lift", hour), LOWEST), 88.0))
        return [round(v, 5) for v in (math.cos(e) * math.sin(a), math.sin(e), -math.cos(e) * math.cos(a))]

    # ---- the clock on the wall -> hour

    def on_the_clock(self, now: datetime) -> float:
        """The reef's hour at a local time: its sunrise (6) and sunset (18) when day.yaml's clock says they are."""
        up, down = self.sun_times(now)
        t = now.hour + now.minute / 60 + now.second / 3600
        dark = up + 24 - down
        if up <= t < down:
            return 6 + 12 * (t - up) / (down - up)
        return (18 + 12 * ((t - down) % 24) / dark) % 24

    def sun_times(self, now: datetime) -> tuple[float, float]:
        """When the reef's sun rises and sets today, in hours of the local clock."""
        out = []
        for real, usual, c in zip(sun_outside(now, **self.location) if self.location else (6, 18), (6, 18),
                                  (self.spec["clock"]["sunrise"], self.spec["clock"]["sunset"])):
            out.append(c["usual"] + c["season"] * (real - usual))
        return out[0], out[1]


def sun_outside(now: datetime, lat: float, lon: float) -> tuple[float, float]:
    """Sunrise and sunset of the day of ``now`` in hours of its own clock, to a few minutes (NOAA's short formula)."""
    g = 2 * math.pi / 365 * (now.timetuple().tm_yday - 1)
    late = 229.18 * (0.000075 + 0.001868 * math.cos(g) - 0.032077 * math.sin(g) - 0.014615 * math.cos(2 * g) - 0.040849 * math.sin(2 * g))
    tilt = (0.006918 - 0.399912 * math.cos(g) + 0.070257 * math.sin(g) - 0.006758 * math.cos(2 * g) + 0.000907 * math.sin(2 * g)
            - 0.002697 * math.cos(3 * g) + 0.00148 * math.sin(3 * g))
    la = math.radians(lat)
    c = math.cos(math.radians(90.833)) / (math.cos(la) * math.cos(tilt)) - math.tan(la) * math.tan(tilt)
    half = math.degrees(math.acos(min(1.0, max(-1.0, c)))) / 15
    zone = (now.utcoffset() or timezone.utc.utcoffset(None)).total_seconds() / 3600
    noon = 12 - lon / 15 - late / 60 + zone
    return noon - half, noon + half
