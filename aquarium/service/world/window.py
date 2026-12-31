"""The glass, as the world needs it: what can be seen, so that nothing arrives or leaves in view."""
from __future__ import annotations

import math

import numpy as np

from aquarium.service.world.compiled import fast, gap, part

# one screen that the room does not place, as views.py makes it
DEFAULT_VIEW = {"eye": [0.0, -0.3, 2.9], "ll": [-1.6, -0.9, 0.0], "lr": [1.6, -0.9, 0.0], "ul": [-1.6, 0.9, 0.0]}
HAZE_M = 23.0                       # further than this from the glass an animal has under 1.5% of its contrast left


class Windows:
    def __init__(self, views: list[dict] | None = None):
        self.sides, self.panes = [], []                     # (eye, planes); (eye, lower left corner, across, up)
        for v in views or [DEFAULT_VIEW]:
            e, ll, lr, ul = (np.array(v[k], float) for k in ("eye", "ll", "lr", "ul"))
            ur = lr + ul - ll
            inward = (ll + ur) / 2 - e
            planes = []
            for a, b in ((ll, lr), (lr, ur), (ur, ul), (ul, ll)):
                n = np.cross(a - e, b - e)
                n /= np.linalg.norm(n)
                planes.append(n if n @ inward > 0 else -n)
            self.sides.append((e, np.array(planes)))
            self.panes.append((e, ll, lr - ll, ul - ll))
        self._eyes, self._planes = np.array([s[0] for s in self.sides]), np.array([s[1] for s in self.sides])

    def sees(self, p: np.ndarray, margin) -> np.ndarray:
        """Whether p (n, 3) is within margin metres of being in a window, haze included."""
        p = np.ascontiguousarray(p, float)
        seen, near = np.zeros(len(p), bool), np.ascontiguousarray(np.broadcast_to(np.asarray(margin, float), len(p)))
        _sees(p, near, self._eyes, self._planes, seen)
        return seen

    def shows(self, p: np.ndarray, terrain) -> np.ndarray:
        """Whether p (n, 3) can be seen: in a window, and no rock in the way."""
        p = np.ascontiguousarray(p, float)
        seen = np.zeros(len(p), bool)
        _shows(p, self._eyes, self._planes, terrain.arrays, seen)
        return seen


@part
def _within(q, margin, eyes, planes, first=0):
    """The first window from ``first`` on that q is in, or less than margin metres beside; -1: none."""
    for w in range(first, len(eyes)):
        inside = True
        for c in range(4):
            n = planes[w, c]
            if (q[0] - eyes[w, 0]) * n[0] + (q[1] - eyes[w, 1]) * n[1] + (q[2] - eyes[w, 2]) * n[2] <= -margin:
                inside = False
                break
        if inside:
            return w
    return -1


@fast
def _sees(p, margin, eyes, planes, seen):
    for i in range(len(p)):
        seen[i] = p[i, 2] > -HAZE_M and _within(p[i], margin[i], eyes, planes) >= 0


@fast
def _shows(p, eyes, planes, reef, seen):
    for i in range(len(p)):
        x, y, z = p[i]
        if z <= -HAZE_M:
            continue
        first = _within(p[i], 0.0, eyes, planes)
        while first >= 0 and not seen[i]:
            ex, ey, ez = eyes[first]
            dx, dy, dz = x - ex, y - ey, z - ez
            far = math.sqrt(dx * dx + dy * dy + dz * dz)
            t, clear = ez / (ez - z), True                      # from where the water begins (z = 0): as far on as there is room, and again
            while t < 0.985:
                d = gap(ex + dx * t, ey + dy * t, ez + dz * t, reef)
                if d <= 0:
                    clear = False
                    break
                t += max(0.8 * d, 0.03) / far
            seen[i] = clear
            first = _within(p[i], 0.0, eyes, planes, first + 1)
