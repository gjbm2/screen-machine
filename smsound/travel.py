"""How a motor-driven panel travels between shut and open (the false painting; owner, 27 Dec): it leaves its sill slowly, runs
steady, and on the way back slows well before the sill and settles on it.  The picture (stream_service/plugins/transitions/
false_painting.py) and the motor's pitch and loudness (panel.py) both follow this, so they agree."""
from __future__ import annotations

import numpy as np

SILL, SILL_U = 0.10, 0.45       # its speed as it meets the sill, and the share of the time spent getting to or from full speed
TOP, TOP_U = 0.5, 0.12          # the same at the top, which is out of sight


def speed(u):
    """At ``u`` (the share of the move's time, 0 shut, 1 open): 0..1 of full speed."""
    u = np.clip(np.asarray(u, float), 0.0, 1.0)

    def ramp(x):
        x = np.clip(x, 0.0, 1.0)
        return x * x * (3.0 - 2.0 * x)
    return np.minimum(SILL + (1.0 - SILL) * ramp(u / SILL_U), TOP + (1.0 - TOP) * ramp((1.0 - u) / TOP_U))


_U = np.linspace(0.0, 1.0, 513)
_AT = np.concatenate([[0.0], np.cumsum((speed(_U[1:]) + speed(_U[:-1])) / 2)])
_AT /= _AT[-1]


def at(u: float) -> float:
    """How far open it is (0..1) at ``u``."""
    return float(np.interp(u, _U, _AT))
