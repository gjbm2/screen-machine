"""The glass, as the world needs it: what can be seen, so that nothing arrives or leaves in view."""
from __future__ import annotations

import numpy as np

# one screen that the room does not place, as views.py makes it
DEFAULT_VIEW = {"eye": [0.0, -0.3, 2.9], "ll": [-1.6, -0.9, 0.0], "lr": [1.6, -0.9, 0.0], "ul": [-1.6, 0.9, 0.0]}
HAZE_M = 23.0                       # further than this from the glass an animal has under 1.5% of its contrast left


class Windows:
    def __init__(self, views: list[dict] | None = None):
        self.sides = []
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

    def sees(self, p: np.ndarray, margin) -> np.ndarray:
        """Whether p (n, 3) is within margin metres of being in a window, haze included."""
        seen = np.zeros(len(p), bool)
        for e, planes in self.sides:
            seen |= ((p - e) @ planes.T > -np.asarray(margin)[..., None]).all(1)
        return seen & (p[:, 2] > -HAZE_M)

    def shows(self, p: np.ndarray, terrain) -> np.ndarray:
        """Whether p (n, 3) can be seen: in a window, and no rock in the way."""
        seen = np.zeros(len(p), bool)
        for e, planes in self.sides:
            glass = e[2] / (e[2] - p[:, 2])                     # the share of the way at which the water begins (z = 0)
            t = glass + np.linspace(0, 1, 60)[:, None] * (0.985 - glass)
            seen |= ((p - e) @ planes.T > 0).all(1) & (terrain.sample(e + (p - e) * t[..., None])[0] > 0).all(0)
        return seen & (p[:, 2] > -HAZE_M)
