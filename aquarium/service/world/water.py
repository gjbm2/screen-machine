"""What the water does to everything in it: one swell, one current, and slow drifts that never repeat.

The swell is the contract's ``u = A cos(k.x - w t + phase)`` along one direction (docs/AQUARIUM.md section 3). Its period
and height wander; ``phase`` is what keeps the water's place while the frequency changes under it.
"""
from __future__ import annotations

import math

import numpy as np

SWELL_M = 0.27                      # metres either way at full height, 5 m of water under a 0.4 m wave
WAVELENGTH_M = 46.0


class Drift:
    """A smooth wander between -1 and 1 at about one swing in ``period`` seconds: sines that never line up again."""

    def __init__(self, rng, period: float):
        self.w = 2 * math.pi / (period * np.array([1.0, 0.618, 1.759, 0.387]))
        self.p = rng.uniform(0, 2 * math.pi, 4)
        self.a = np.array([0.42, 0.26, 0.2, 0.12])

    def __call__(self, t: float) -> float:
        return float((self.a * np.sin(self.w * t + self.p)).sum())


class Water:
    def __init__(self, rng):
        a = rng.uniform(0.25, 0.6)                              # mostly across the window, so that it is seen
        self.dir = np.array([math.cos(a), math.sin(a)])         # x, z
        self.k = 2 * math.pi / WAVELENGTH_M
        self._height, self._period = Drift(rng, 95.0), Drift(rng, 160.0)
        self._tide, self._veer = Drift(rng, 1500.0), Drift(rng, 1100.0)
        self._side = rng.choice([-1.0, 1.0])
        self.angle = rng.uniform(0, 2 * math.pi)                # of the swell, integrated
        self.swell = 1.0                                        # the breeze's say in it (service/breeze.py), eased there
        self.move(0.0, 0.0)

    def move(self, t: float, dt: float) -> None:
        self.t = t
        self.height = self.swell * SWELL_M * (0.675 + 0.325 * max(-1.0, min(1.0, 1.4 * self._height(t))))
        # the plug-in multiplies a 32-bit frequency by the time: use exactly that number, or the phase would creep
        self.w = float(np.float32(2 * math.pi / (7.2 + 1.2 * self._period(t))))
        self.angle = (self.angle + self.w * dt) % (2 * math.pi)
        # the tide: it slackens and turns now and then, and the plankton eaters turn round with it, one at a time
        flow = 0.12 * math.tanh(self._side * 2.2 * (0.45 + self._tide(t)))
        a = 0.35 + 0.45 * self._veer(t)
        self.current = np.array([flow * math.cos(a), 0.0, flow * math.sin(a)])

    def sway(self, x: np.ndarray, z: np.ndarray) -> np.ndarray:
        """Metres the water at rest at (x, z) is displaced along ``dir`` now."""
        return self.height * np.cos(self.k * (self.dir[0] * x + self.dir[1] * z) - self.angle)

    def surge(self, x, z, ahead: float = 0.0):
        """How fast that is, metres a second along ``dir``, some seconds ahead."""
        return self.height * self.w * np.sin(self.k * (self.dir[0] * x + self.dir[1] * z) - self.angle - self.w * ahead)

    def params(self, t: float) -> tuple:
        """The SURGE block of a STATE message whose world time is t."""
        phase = (self.w * t - self.angle) % (2 * math.pi)
        return (self.dir[0], self.dir[1], self.height, self.k, self.w, phase, self.current[0], self.current[2])
