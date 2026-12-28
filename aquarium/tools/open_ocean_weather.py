"""The open ocean by its hours and its winds: a still at each hour and wind, lit and blown as the service would do it (aq_open_ocean.weather()).

    PY="$HOME/.venvs/sm-aquarium/bin/python -m aquarium.tools.unreal_jobs"
    $PY add open-ocean --minutes 12 --who "open ocean" "scene_still --module aq_open_ocean --name oo_lvl --steps level --call \"level=level('south-screen', 'b')\"" \
        "open_ocean_weather --hours 6.2 12 17.8 0 --breeze 0.5"
    ... open_ocean_weather --hours 12 --breeze 0 1                     # glassy calm, and a gale
    ... open_ocean_weather --hours 12 --breeze 1 --clip 150            # a clip of a level built with level(..., 'tape')

The level must be built (and posed) already: this makes only pictures. The day and its wind come from the scene's day file (--day; the service's is
aquarium/scene/open-ocean-day.yaml); the sea's settings go in as the picture's console variables, the swell (its height, and so the storm) into
the collection as the plug-in would. Pictures: <workspace>/renders/unreal/oo_<name>_h<hour>_b<wind>/.
"""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

import numpy as np
import yaml

from aquarium.service.daylight import Day
from aquarium.tools import scene_still
from aquarium.tools.common import AQ

STORM = {"from": 1.6, "to": 6.0}                # as aq_open_ocean.STORM


def wind(spec: dict, level: float) -> tuple[dict, float]:
    """(the sea's console variables, the swell) at a level of the scene's own wind, as breeze.settings() with its table."""
    t = spec["wind"]
    return {n: round(float(np.interp(level, t["at"], v)), 3) for n, v in t.items() if n.startswith("sm.")}, float(np.interp(level, t["at"], t["swell"]))


def surge(scene: dict, swell: float) -> list[float]:
    """Surge0 as the plug-in writes it (SMSubsystem.cpp), and the phase's rad/s: the scene's first train, so much higher."""
    travel, period, length, heading, _ = scene["water"]["swell"][0]
    h, q = math.radians(heading), 2 * math.pi / length
    return [round(math.sin(h), 6), round(math.cos(h), 6), round(100 * travel * swell, 4), round(q / 100, 8), round(2 * math.pi / period, 6)]


def storm(swell: float) -> float:
    s = min(max((swell - STORM["from"]) / (STORM["to"] - STORM["from"]), 0.0), 1.0)
    return round(s * s * (3 - 2 * s), 4)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--day", default=str(AQ / "scene" / "open-ocean-day.yaml"))
    ap.add_argument("--hours", type=float, nargs="+", default=[12.0])
    ap.add_argument("--breeze", type=float, nargs="+", default=[0.5], help="the scene's wind, 0 calm .. 1 a gale")
    ap.add_argument("--name", default="")
    ap.add_argument("--size", default="1920x1080")
    ap.add_argument("--percent", type=float, default=60)
    ap.add_argument("--clip", type=int, default=0, help="frames of the level's recording instead of one picture")
    a = ap.parse_args()
    spec = yaml.safe_load(Path(a.day).read_text())
    scene = json.loads((AQ / "scene" / "open-ocean.json").read_text())
    for hour in a.hours:
        for level in a.breeze:
            day = Day(spec)
            day.hour = hour
            light, (cvars, swell) = day.light(hour), wind(spec, level)
            s0, st = surge(scene, swell), storm(swell)
            name = f"oo_{a.name + '_' if a.name else ''}h{round(hour * 100):04d}_b{round(level * 100):03d}"
            print(f"{name}: hour {hour:g}, night {day.night}, wind {level:g} {cvars}, swell {swell:.2f}, storm {st}", flush=True)
            more = f"light={light!r}, built={spec['built']!r}, storm={st!r}, surge={s0!r}, cvars={cvars!r}, percent={a.percent!r}"
            call = (f"still=clip({{out}}, {{w}}, {{h}}, frames={a.clip}, {more})" if a.clip else f"still=still({{out}}, {{w}}, {{h}}, {more})")
            scene_still.main(["--module", "aq_open_ocean", "--name", name, "--steps", "still", "--size", a.size, "--call", call])


if __name__ == "__main__":
    main()
