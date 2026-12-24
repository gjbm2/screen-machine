"""A tank behind each TV: where it stands and how large it is, from the windows a world is given (aquarium/handover/platform/base.md).

    from aquarium.service.world.tanks import tanks
    T = tanks(self.views, [TS.read(t["shell"]) for t in scene["tanks"]])        # left to right, each fitted to its pane
    T[0].origin                                 # (3,) metres: where the shell's own frame (tank_shell.py) stands in the world
    T[0].room                                   # what solids.make(rooms=...) takes

A Lab screen that stands for a TV has that TV's window, and makes no second tank. Where the glass is and how a shell fits it is tank_shell.py's.
"""
from __future__ import annotations

from dataclasses import dataclass, replace

import numpy as np

from aquarium.service.world import tank_shell as TS

APART = 2.33                    # metres of wall before a tank that has no window here: nobody at another window sees into it
SAME = 0.02                     # metres: two windows no further apart than this are one


@dataclass(frozen=True)
class Tank:
    origin: np.ndarray          # the middle of the bottom edge of its front glass, in the world
    shell: TS.Shell             # its settings, as wide and high as it is here
    views: tuple                # the windows that look into it; none for a tank with no TV in this house

    @property
    def box(self) -> tuple:
        """x0, x1, y0, y1, z0, z1 in the world: glass to glass, the floor to the water's surface, the back to the front glass."""
        (x, y, z), s = (float(v) for v in self.origin), self.shell
        return x - s.width / 2, x + s.width / 2, y, y + s.level, z - s.depth, z

    @property
    def room(self) -> dict:
        """As solids.make() takes a room."""
        return {"box": self.box, "bed": tuple(self.shell.substrate), "air": self.shell.air}


def pane(view: dict) -> dict:
    """A world's view as tank_shell.py takes a pane."""
    p = {k: np.asarray(view[k], float) for k in ("ll", "lr", "ul")}
    return {**p, "width": float(np.linalg.norm(p["lr"] - p["ll"])), "height": float(np.linalg.norm(p["ul"] - p["ll"]))}


def windows(views: list[dict] | None) -> list[list[dict]]:
    """The different windows from left to right, each with every view that is of it. Without any: the room's own TVs, or one plain 75-inch pane."""
    if not views:
        try:
            from aquarium.service import panes
            views = panes.as_views(TS.panes())
        except Exception:                                             # no room here
            views = []
        views = views or [{"ll": [-.825, -.464, 0], "lr": [.825, -.464, 0], "ul": [-.825, .464, 0], "eye": [0, -.065, 1.5]}]
    out: list[list[dict]] = []
    for v in sorted(views, key=lambda v: v["ll"][0] + v["lr"][0]):
        mine = next((w for w in out if all(np.abs(np.subtract(w[0][k], v[k])).max() < SAME for k in ("ll", "lr", "ul"))), None)
        out.append([v]) if mine is None else mine.append(v)
    return out


def tanks(views: list[dict] | None, shells, size: float = 1.0) -> list[Tank]:
    """shells: a Shell for each tank, left to right, or a single one for a tank behind every window. With fewer windows than shells, the rest stand
    further along the wall: who lives in a scene does not hang on how many TVs a house has. With more, the last windows have no tank.
    size: the box is so many times the pane's width and height, about its middle; boxes that would overlap become one round all their windows,
    with the first one's settings."""
    wins = windows(views)
    each = [shells] * len(wins) if isinstance(shells, TS.Shell) else list(shells)
    out = []                                                          # [x0, x1, y0, y1, z, shell, views]
    for k, shell in enumerate(each):
        p = pane(wins[min(k, len(wins) - 1)][0])
        x, y, z = TS.place(p)
        if k >= len(wins):
            x += (k - len(wins) + 1) * (p["width"] * size + APART)
        w, h, y = p["width"] * size / 2, p["height"] * size / 2, y + p["height"] / 2
        out.append([x - w, x + w, y - h, y + h, z, shell, tuple(wins[k]) if k < len(wins) else ()])
    k = 0
    while size > 1 and k < len(out) - 1:                              # one that has grown may reach the next: look again from the first
        a, b = out[k], out[k + 1]
        if b[0] < a[1]:
            out[k:k + 2] = [[min(a[0], b[0]), max(a[1], b[1]), min(a[2], b[2]), max(a[3], b[3]), a[4], a[5], a[6] + b[6]]]
            k = 0
        else:
            k += 1
    return [Tank(np.array([(x0 + x1) / 2, y0, z]), replace(s, width=float(x1 - x0), height=float(y1 - y0)), v) for x0, x1, y0, y1, z, s, v in out]
