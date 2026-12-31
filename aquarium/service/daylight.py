"""The time of day on the reef (aquarium/scene/day.yaml): one value in, the engine's light and the animals' night out.

    day = Day(spec, location)
    day.follow(0.2) | day.follow("auto")        # the scene's daylight 0..1, or the clock on the wall
    day.engine(built)                           # another engine: what its level has, by path; it has been told nothing
    sets = day.step(now)                        # {path: value} to send with a ramp of RAMP_S, often {}
    day.night                                   # 0 the animals' day .. 1 their night

A jump runs through the hours between in a few seconds. Where that would swing the sun's pattern across the sand, the sun
goes out first, as behind a cloud, turns while nobody can see it, and comes back in its new place. The clock's own changes
go out in steps too small to see: the sun's direction in particular only now and then, because every shadow is drawn
again while it moves.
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
DEPTH_M = 3.1                           # from the surface to the sand: how far a turn of the sun carries its pattern
MOST_SLIDE = 0.5                        # metres the pattern may travel in one round in full view (0.25 m/s)
CLOUD = {"sun.intensity": 0.06, "mpc.Caustics": 0.0, "mpc.Rays": 0.0}       # the sun while it turns, times the level's own
# the engine's path -> the key in day.yaml that moves it, and the digits sent. A scene's day has the keys and the paths (`built`) it needs
PATHS = {"sun.intensity": ("sun", 4), "sun.shafts": ("shafts", 3), "sun.color": ("color", 4), "sky.intensity": ("sky", 4), "sky.color": ("sky_color", 4),
         "water.color": ("water", 4), "exposure.bias": ("exposure", 3), "mpc.Caustics": ("caustics", 3), "mpc.Rays": ("rays", 3)}
LATER = ("sun.shafts", "sky.color", "water.color")
# a change worth telling, in the path's own units
STEP = {"sun.intensity": 0.3, "sun.shafts": 0.05, "sun.color": 0.012, "sun.dir": 0.007, "sky.intensity": 0.008,
        "sky.color": 0.012, "water.color": 0.012, "exposure.bias": 0.02,
        "mpc.Caustics": 0.02, "mpc.Rays": 0.02}


class Day:
    takes = "daylight"                      # the viewer's setting that follow() gets

    def __init__(self, spec: dict, location: dict | None = None, now=lambda: datetime.now().astimezone()):
        self.spec, self.location, self.now = spec, location or {}, now
        keys = sorted(spec["keys"], key=lambda k: k["hour"])
        self.hours = [k["hour"] for k in keys]
        self.keys = {n: np.array([k[n] for k in keys], float) for n in keys[0] if n != "hour"}
        self.follows: float | str = 0.7
        self.hour = self.goal()
        self.next = 0.0
        self.turning = False
        self.engine(spec["built"])

    def follow(self, value) -> None:
        if value != "auto":
            value = float(value)
            if not 0 <= value <= 1:
                raise ValueError(f"daylight is 0..1 or 'auto', not {value}")
        self.follows = value

    def engine(self, built: dict) -> None:
        """built: what it says of its own light. A plug-in from before Dec 2026 says nothing, and does not know the paths in LATER."""
        self.built = {**self.spec["built"], **built}
        self.later = all(p in built for p in LATER if p in self.spec["built"])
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
        light = self.light(self.hour)
        self._turn(light, at_once)
        out = {p: v for p, v in light.items() if v != self.sent[p]
               and (exact or np.abs(np.subtract(v, self.sent[p])).max() >= STEP[p])}
        self.sent.update(out)
        if out:
            self.next = now + EVERY_S
        return out

    def _turn(self, light: dict, at_once: bool) -> None:
        """A big turn of the sun, in ``light``: one round to dim it, one to turn it to where it is going in the end, then up."""
        if at_once or "across" not in self.keys:
            return
        was, goal = self.sent["sun.dir"], self._sun(self.goal())
        if not (self.turning or _slide(was, light["sun.dir"]) > MOST_SLIDE):
            return
        self.turning = True
        cloud = {p: round(self.built[p] * v, 4) for p, v in CLOUD.items() if p in self.built}
        if _slide(was, goal) <= MOST_SLIDE:                         # it is there: up again, whatever the hour is meanwhile
            light["sun.dir"] = goal
            self.turning = self.hour != self.goal() and self.follows != "auto"
            return
        dim = all(self.sent[p] <= v + STEP[p] for p, v in cloud.items())
        light.update({p: min(light[p], v) for p, v in cloud.items()})
        light["sun.dir"] = goal if dim else was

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
        """Every path's value, as far as the engine and this scene's day know them."""
        light = self._light(hour)
        if not self.later:                                  # one light for the water and the reef: half way between what each should have
            level = np.sqrt(np.prod([self._at(k, hour)[1] for k in ("water", "sky_color") if k in self.keys]))
            light = {p: v for p, v in light.items() if p not in LATER}
            if "sky.intensity" in light:
                light["sky.intensity"] = round(light["sky.intensity"] * level, 4)
        return light

    def _light(self, hour: float) -> dict:
        """The level's own, times what the day has for each path. At noon exactly the level's own, but for where the sun stands."""
        out = dict(self.built)
        if "across" in self.keys:
            out["sun.dir"] = self._sun(hour)
        for path, (key, digits) in PATHS.items() if hour != NOON else ():
            if path not in out or key not in self.keys:
                continue
            if path == "exposure.bias":
                out[path] = round(out[path] + self._at(key, hour), digits)
            elif isinstance(out[path], (int, float)):
                out[path] = round(out[path] * self._at(key, hour), digits)
            else:
                v = out[path] * self._at(key, hour)
                out[path] = [round(float(c), digits) for c in (v if path == "water.color" else np.minimum(v, 1))]    # a lamp's colour goes to 1
        return out

    def _sun(self, hour: float) -> list[float]:
        """Towards the sun or the moon as it stands under water, world frame."""
        x, z = (math.tan(math.radians(self._at(n, hour))) for n in ("across", "ahead"))      # so it can pass overhead
        k = min(1.0, 1 / (math.tan(math.radians(LOWEST)) * max(math.hypot(x, z), 1e-6)))
        v = k * x, 1.0, -k * z
        return [round(c / math.hypot(*v), 5) for c in v]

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


def _slide(a, b) -> float:
    """How far the light's pattern travels over the sand when the sun goes from one direction to the other, metres."""
    return DEPTH_M * math.hypot(a[0] / a[1] - b[0] / b[1], a[2] / a[1] - b[2] / b[1])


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
