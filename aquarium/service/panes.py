"""Any scene's windows, as its world and its films want them: the same windows the service gives the engine (views.py), as arrays.

    from aquarium.service import panes
    p = panes.panes("big-tank")                 # a scene the service knows (config.EXHIBITS): its scale and its eye
    p = panes.panes(scale=1.0, eye_back=2.6)    # a scene it does not know yet: its numbers given here
    p["south-screen"]                           # {"eye", "ll", "lr", "ul", "mid", "width", "height"}: world metres, numpy
    World(None, seed, panes.as_views(p))        # what a world's `views` argument takes
    panes.floor("big-tank")                     # the room's floor in the world's frame (y, metres), or None when the room places no screen

The world's frame is views.py's: origin at the screens' mean centre, x to the viewer's right, y up, the water behind the glass at z < 0.
A pane is 16:9 and may stand at any angle; nothing here assumes that it lies in the plane z = 0.

Not here: the tank behind the glass (its depth, its back wall, its surface). Those are the scene's own.
"""
from __future__ import annotations

import numpy as np

import smconfig

from . import views


def _numbers(exhibit, scale, eye_back, eye_drop):
    if exhibit is None:
        return (1.0 if scale is None else scale), eye_back, eye_drop
    from . import config                    # here, not at the top: it brings every scene's world with it
    if exhibit not in config.EXHIBITS:
        raise KeyError(f"no scene named {exhibit!r}: the service knows {sorted(config.EXHIBITS)}; give scale, eye_back and eye_drop instead")
    e = config.EXHIBITS[exhibit]
    return (e.scale if scale is None else scale), (e.eye_back if eye_back is None else eye_back), (e.eye_drop if eye_drop is None else eye_drop)


def panes(exhibit: str | None = None, *, scale: float | None = None, eye_back: float | None = None, eye_drop: float | None = None,
          strength: float | None = None, around: dict | None = None, dep: smconfig.Deployment | None = None) -> dict[str, dict]:
    """Every live screen -> its window. `strength`: the scene's own eye_strength, else 0.5, the service's --eye-strength (unless the
    deployment's flags say otherwise)."""
    scale, eye_back, eye_drop = _numbers(exhibit, scale, eye_back, eye_drop)
    if strength is None:
        from . import config
        own = config.EXHIBITS[exhibit].eye_strength if exhibit is not None else None
        strength = 0.5 if own is None else own
    if around is None and exhibit is not None:
        from . import config
        around = config.EXHIBITS[exhibit].around
    out = {}
    for s, w in views.windows(dep, strength, scale, eye_back, eye_drop, around).items():
        p = {k: np.array(v, float) for k, v in w.items()}
        p["mid"] = (p["lr"] + p["ul"]) / 2
        p["width"], p["height"] = float(np.linalg.norm(p["lr"] - p["ll"])), float(np.linalg.norm(p["ul"] - p["ll"]))
        out[s] = p
    return out


def as_views(panes: dict[str, dict]) -> list[dict]:
    """The windows as a world is given them: plain lists, one per screen."""
    return [{k: [float(x) for x in p[k]] for k in ("ll", "lr", "ul", "eye")} for p in panes.values()]


def floor(exhibit: str | None = None, *, scale: float | None = None, dep: smconfig.Deployment | None = None) -> float | None:
    """The room's floor as a height in the world's frame: below the origin by the placed screens' mean height (the wall of screens stands upright)."""
    scale = _numbers(exhibit, scale, None, None)[0]
    dep = dep or smconfig.deployment()
    try:
        placed = views._room(dep)[1]
    except (OSError, ValueError):
        return None
    heights = [float(placed[s]["at"][2]) for s in smconfig.live_screens(dep) if s in placed]
    return -float(np.mean(heights)) * scale if heights else None
