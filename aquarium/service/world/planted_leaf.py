"""The planted view's falling leaves: now and then a leaf lying on the surface of the discus tank soaks, sinks, and flutters down to the litter.

Not an animal and not a swimming body, so not swim.py's: a thin plate falling through still water, by the quasi-steady model of Andersen, Pesavento and
Wang (J. Fluid Mech. 541, 2005), per unit span, in a vertical plane that turns slowly as it falls (which makes the spiral of a real leaf):

    (m + m11) du/dt = (m + m22) v w - rho G v - Fu - g' sin(theta)        u, v: its speed along its chord and across it; w: its turning
    (m + m22) dv/dt = -(m + m11) u w + rho G u - Fv - g' cos(theta)       G: the circulation round it, -C_T l u v / |V| + C_R l^2 w / 2
    (I + Ia) dw/dt = (m11 - m22) u v - tau                                F: the drag, rho l / 2 (A - B (u^2 - v^2) / |V|^2) |V| (u, v)
                                                                          g': its weight less the water's, per unit span

With these sizes (a leaf 6 cm long, half a millimetre thick, barely heavier than water) its moment of inertia is tiny beside the water's, so it flutters,
gliding to one side and the other, and does not tumble; it comes down at 1.5 to 3 cm/s. Where it meets the bed or the wood it stops, and lies down flat.
A leaf begins lying on the surface, as light as the water, and grows heavier as it soaks (soak_s); the next one begins when one has come to rest and its
clock says so (every_s), and of the three the one that has lain longest begins again (it has lain among two hundred others for a quarter of an hour).
Every number is in aquarium/scene/planted.json, "falling".
"""
from __future__ import annotations

import math

import numpy as np

from aquarium.service.world import solids as SO

RHO, G = 1000.0, 9.81
A, B, C_T, C_R, MU1, MU2 = 1.4, 1.0, 1.2, math.pi, .2, .2          # Andersen et al. (2005), their fitted values


class Falling:
    """`row`: the scene's "falling"; `S` the solids of the tanks; `room` which tank they fall in; `origin` that tank's; `surface` the water's height there."""

    def __init__(self, row: dict, S: SO.Set, room: int, origin, surface: float, seed: int):
        self.row, self.S, self.room = row, S, int(room)
        self.n = n = int(row["count"])
        self.rng = np.random.default_rng([seed, 191])
        self.origin, self.surface = np.asarray(origin, float), float(surface)
        self.l, self.h = np.array(row["chord"], float), float(row["thick"])
        self.X, self.R = np.zeros((n, 3)), np.tile(np.eye(3), (n, 1, 1))
        self.phi, self.theta, self.roll = self.rng.uniform(0, 2 * np.pi, n), np.zeros(n), np.zeros(n)
        self.u, self.v, self.w = np.zeros(n), np.zeros(n), np.zeros(n)
        self.rho_s = np.full(n, float(row["density"][0]))
        self.age = np.full(n, 1e9)                                  # seconds since it began on the surface
        self.lay = np.ones(n, bool)                                 # at rest on the bed or the wood (or not yet begun)
        self.t, self.next = 0.0, self.rng.uniform(*row["first_s"])
        for i in range(n):                                          # each has already fallen once: they lie on the bed among the litter
            self._place(i, self.rng.uniform(.05, .95))
            self._settle(i)

    # -- a leaf

    def _place(self, i, y=None):
        """At the surface (or, dealt, `y` of the way down), somewhere over the tank, flat."""
        b = self.S.box[self.room]
        x, z = self.rng.uniform(b[0] + .08, b[1] - .08), self.rng.uniform(b[4] + .06, b[5] - .08)
        top = self.surface - .002
        self.X[i] = (x, top if y is None else b[2] + (top - b[2]) * y, z)
        self.phi[i], self.theta[i], self.roll[i] = self.rng.uniform(0, 2 * np.pi), self.rng.normal(0, .05), 0.0
        self.u[i] = self.v[i] = self.w[i] = 0.0
        self.age[i], self.lay[i] = 0.0, False
        self.rho_s[i] = self.row["density"][0]

    def _settle(self, i):
        """Down until it touches the bed or something on it."""
        for _ in range(400):
            gap = SO.nearest_many(self.X[i:i + 1], self.room, self.S, True)[0][0]
            if gap < .0015:
                break
            self.X[i, 1] -= max(gap - .001, .0005)
        self.theta[i], self.lay[i], self.age[i] = 0.0, True, 1e9
        self._turn(i)

    def _turn(self, i):
        """Its attitude: chord along the way it glides, face up; for the wire, as a fish's (x right, y up, z from the nose to the tail)."""
        c, s = math.cos(self.phi[i]), math.sin(self.phi[i])
        hz = np.array([c, 0.0, s])
        th = self.theta[i]
        e1 = hz * math.cos(th) + np.array([0, 1.0, 0]) * math.sin(th)           # along the chord
        e2 = -hz * math.sin(th) + np.array([0, 1.0, 0]) * math.cos(th)          # its face
        e3 = np.cross(e1, e2)
        r = self.roll[i]
        e2, e3 = e2 * math.cos(r) + e3 * math.sin(r), e3 * math.cos(r) - e2 * math.sin(r)
        self.R[i] = np.stack([e3, e2, -e1], 1)

    # -- a tick

    def step(self, dt: float, water=None) -> None:
        """`water` (n, 3): the current at each, which carries it."""
        self.t += dt
        row = self.row
        if self.t >= self.next and self.lay.all():
            i = int(np.argmax(np.where(self.lay, self.age, -1)))
            self._place(i)
            self.next = self.t + self.rng.uniform(*row["every_s"])
        for i in np.flatnonzero(~self.lay):
            self.age[i] += dt
            soak = min(self.age[i] / row["soak_s"], 1.0)
            self.rho_s[i] = row["density"][0] + (row["density"][1] - row["density"][0]) * soak * soak
            for _ in range(8):
                self._fall(i, dt / 8)
            if water is not None:
                self.X[i] += np.asarray(water[i], float) * dt
            self.X[i, 1] = min(self.X[i, 1], self.surface - .002)
            # the wobble about its chord, which the plane model leaves out: small and slow
            self.roll[i] = .18 * math.sin(1.3 * self.age[i] + i) * min(self.age[i] / 5, 1)
            gap, way, kind, _ = SO.nearest_many(self.X[i:i + 1], self.room, self.S)
            reach = .5 * self.l[i] * abs(math.sin(self.theta[i])) + .0015
            if gap[0] < reach and kind[0] != SO.SURFACE:                                      # it has come down on something: it stops, and lies down
                self.X[i] += way[0] * (reach - gap[0])
                if way[0][1] > .5 or self.age[i] > row["soak_s"] * 3:
                    self.theta[i], self.roll[i], self.lay[i], self.age[i] = 0.0, 0.0, True, 0.0
                else:                                               # off a steep root it slides and goes on
                    vn = self.v[i]
                    self.v[i], self.u[i] = -.2 * vn, .5 * self.u[i]
            self._turn(i)
        self.age[self.lay] += dt

    def _fall(self, i, dt):
        l, h = self.l[i], self.h
        m, mf = self.rho_s[i] * l * h, RHO * l * h
        m11, m22 = RHO * math.pi * h * h / 4, RHO * math.pi * l * l / 4
        I, Ia = m * l * l / 12, RHO * math.pi * l ** 4 / 128
        u, v, w, th = self.u[i], self.v[i], self.w[i], self.theta[i]
        V = math.sqrt(u * u + v * v) + 1e-9
        gp = (m - mf) * G
        circ = -C_T * l * u * v / V + .5 * C_R * l * l * w
        drag = .5 * RHO * l * (A - B * (u * u - v * v) / (V * V)) * V
        scale = math.sqrt(abs(gp) / (RHO * l)) + 1e-6
        tau = math.pi / 64 * RHO * l ** 4 * (MU1 * scale / l + MU2 * abs(w)) * w
        du = ((m + m22) * v * w - RHO * circ * v - drag * u - gp * math.sin(th)) / (m + m11)
        dv = (-(m + m11) * u * w + RHO * circ * u - drag * v - gp * math.cos(th)) / (m + m22)
        dw = ((m11 - m22) * u * v - tau) / (I + Ia)
        self.u[i], self.v[i] = u + du * dt, v + dv * dt
        self.w[i] = w + dw * dt
        self.theta[i] = th + self.w[i] * dt
        c, s = math.cos(self.phi[i]), math.sin(self.phi[i])
        ct, st = math.cos(self.theta[i]), math.sin(self.theta[i])
        along = self.u[i] * ct - self.v[i] * st                     # the plane's own horizontal, and up
        up = self.u[i] * st + self.v[i] * ct
        self.X[i] += np.array([c * along, up, s * along]) * dt
        self.phi[i] += self.rng.normal(0, self.row["turns"]) * math.sqrt(dt)
