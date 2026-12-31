"""The penguins' pool: its numbers (aquarium/scene/penguins.json, `set` and `window`) as a floor, as solids for the birds, and as what each window shows.

One pool behind the wall, a window for each TV: one curved acrylic panel whose mouth is the TV's whole face, bulging `window.depth` out into the pool
(aquarium/handover/penguins.md, "The window, 28 Dec"). Metres; x to the viewer's right, 0 midway between the TVs; y up, 0 the TVs' middle; the TV's
surface is z = 0 and the pool lies behind it. In the file, heights are from `window.middle` and `out` is metres out from the pool's near wall.
"""
from __future__ import annotations

import numpy as np

from aquarium.service.world import solids as SO

ASPECT = 9 / 16
HALF = (0.825, 0.464)                      # a TV's half width and half height (panes.panes): the pool's solids only; Glass reads its own pane
N_WATER = 1.333


def ss(x, a, b):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def panes_of(scene: dict) -> dict:
    """Each TV's window by the eye the picture is drawn for: somebody standing in front of it (`window.stand`, the engine's camera too)."""
    from aquarium.service import panes
    e = scene["eye"]
    return panes.panes(scale=1.0, eye_back=scene["window"].get("stand", e["back"]), eye_drop=e["drop"], strength=e["strength"])


def ring_middle(window: dict, mid_y: float = 0.0, width: float = 1.65) -> float:
    """The height the pool's numbers are measured from (room metres): `window.middle`."""
    return float(window["middle"])


def panel(window: dict, x, y, half):
    """The glass at places (x, y) from a window's middle: (its z, dz/dx, dz/dy, r). `half`: the TV's half width and half height. r < 1 on the glass;
    beyond it z is 0. The same sums as aquarium/unreal/Shaders/penguins_lens.hlsl and penguins_panel.hlsl (`glass`).
    form "pillow" (28 Dec, owner: the first shape's bend crowded into a band at the edge, "not intuitive"): z = -D (1 - |x/a|^p)(1 - |y/b|^p), one even curve
    over the whole panel, meeting all four edges of the frame by itself (square corners, no knee); r = max(|x/a|, |y/b|).
    Otherwise (the first panel): z = -D (1 - r^p), r = ((x/a)^q + (y/b)^q)^(1/q), a flat middle and edges rolling back steeply, corners rounded by q."""
    a, b = half
    p, D = window["roll"], window["depth"]
    ux, uy = np.maximum(np.abs(x) / a, 1e-9), np.maximum(np.abs(y) / b, 1e-9)
    if window.get("form") == "pillow":
        r = np.maximum(ux, uy)
        on = r < 1
        gx, gy = 1 - np.minimum(ux, 1) ** p, 1 - np.minimum(uy, 1) ** p
        zx = np.where(on, D * gy * p * ux ** (p - 1) / a * np.sign(x), 0.0)
        zy = np.where(on, D * gx * p * uy ** (p - 1) / b * np.sign(y), 0.0)
        return np.where(on, -D * gx * gy, 0.0), zx, zy, r
    q = window["corner"]
    m = ux ** q + uy ** q
    r = m ** (1 / q)
    on = r < 1
    rp = np.where(on, r ** p, 1.0)
    # z = -D (1 - r^p); dr/dx = r^(1-q) ux^(q-1) / a * sign(x)
    k = p * np.where(on, r ** (p - q), 0.0) * D
    zx = k * ux ** (q - 1) / a * np.sign(x)
    zy = k * uy ** (q - 1) / b * np.sign(y)
    return -D * (1 - rp), zx, zy, r


def rock_shape(s: dict, r: dict) -> tuple[np.ndarray, float]:
    """A rock of `set.rocks` as its solid: (half sizes along x, y, z; how high its middle stands over the floor). Its shape's radii times its size, turned by its
    `yaw` (quarter turns only, so the solid stays upright and square to the pool)."""
    radii, up = s["shapes"][r["shape"]]
    k = r.get("size", 1.0)
    half = np.array(radii, float) * k
    if round(r.get("yaw", 0) / 90) % 2:
        half = half[[2, 1, 0]]
    return half, up * k


class Pool:
    """The pool as numbers. `gy`: the height of the glass's middle; `deep`: how far behind the TV's surface the glass's rim, and the near wall, are."""

    def __init__(self, scene: dict, gy: float):
        w, s = scene["window"], scene["set"]
        self.s, self.w, self.gy, self.deep = s, w, gy, float(w["rim_deep"])
        self.top = gy + s["level"]
        self.rocks = []
        for r in s["rocks"]:
            x, out, (half, up) = r["x"], r["out"], rock_shape(s, r)
            z = -(self.deep + out)
            self.rocks.append((np.array([x, float(self.floor(np.array([x]), np.array([z]))[0]) + up, z]), half))
        p = s["pipe"]
        z = -(self.deep + p["out"])
        self.pipe = (np.array([p["x"], float(self.floor(np.array([p["x"]]), np.array([z]))[0]), z]), p["radius"], p["high"])

    def floor(self, x, z):
        """The floor's height at a place; above the surface where the beach and the bank are."""
        s, out = self.s, -(np.asarray(z) + self.deep)
        depth = s["level"] + s["floor"] + s["trough"] * ss(out, *s["trough_out"]) - s["shelf"] * ss(out, *s["shelf_out"])
        hx, ho, hd, ha, hb = s["hollow"]
        depth = depth + hd * np.exp(-((x - hx) / ha) ** 2 - ((out - ho) / hb) ** 2)
        depth = depth + 0.05 * np.sin(1.3 * x + 0.4) * np.sin(0.9 * out)                      # never a billiard table
        ramp = ss(x, *s["beach"]) * (1 - ss(x, *s["bank"]))
        return self.top - (depth * ramp - s["ashore"] * (1 - ramp))

    def parts(self, p):
        """For the sketch: distance to each part: floor, rocks, pipe, walls."""
        fl = 0.6 * (p[:, 1] - self.floor(p[:, 0], p[:, 2]))
        rk = np.full(len(p), 1e9)
        for c, r in self.rocks:
            n = np.linalg.norm((p - c) / r, axis=1)
            rk = np.minimum(rk, (n - 1) * r.min() * 0.9)
        c, r, h = self.pipe
        dr = np.hypot(p[:, 0] - c[0], p[:, 2] - c[2]) - r
        dy = np.abs(p[:, 1] - c[1] - h / 2) - h / 2
        pipe = np.minimum(np.maximum(dr, dy), 0) + np.hypot(np.maximum(dr, 0), np.maximum(dy, 0))
        wall = np.minimum.reduce([p[:, 2] + self.deep + self.s["far"], self.s["right"] - p[:, 0], -self.deep - p[:, 2]])
        return fl, rk, pipe, wall

    def dist(self, p):
        return np.minimum.reduce(self.parts(p))

    def bases(self, middles) -> list[np.ndarray]:
        """The middle of each window's mouth, on the TV's face (the TVs' middles are y = 0); `middles`: the x of each TV's middle."""
        return [np.array([x, 0.0, -self.deep]) for x in middles]

    def domes(self, middles) -> list[np.ndarray]:
        """The middle of each window's glass, as far out as the panel reaches: what a bird comes to look into."""
        return [c - np.array([0, 0, self.w["depth"]]) for c in self.bases(middles)]

    def solids(self, middles) -> SO.Set:
        """The pool as the birds meet it. Room 0: the pool, open above. Room 1: ashore, where a standing bird meets nothing. `what`: 1 rock, 2 the pipe, 3 a
        window's glass, which stands out into the water (as the half ellipsoid that fills the TV's face: within 4 cm of the panel)."""
        s, cell = self.s, .25
        x0, x1, z0, z1 = s["left"], s["right"], -(self.deep + s["far"]), -self.deep
        xs, zs = np.arange(x0, x1 + cell, cell), np.arange(z0, z1 + cell, cell)
        X, Z = np.meshgrid(xs, zs)
        out = [{"form": "ellipsoid", "at": c, "half": r, "what": 1} for c, r in self.rocks]
        c, r, h = self.pipe
        out.append({"form": "capsule", "from": c, "to": c + [0, h - r, 0], "radius": r, "what": 2})
        out += [{"form": "ellipsoid", "at": g, "half": (*HALF, 1.05 * self.w["depth"]), "what": 3} for g in self.bases(middles)]      # the panel, near enough
        return SO.make(rooms=[{"box": (x0, x1, None, self.top, z0, z1), "air": True, "bed": {"x0": x0, "z0": z0, "cell": cell, "h": self.floor(X, Z)}},
                              {"box": None, "air": True}], solids=out)


# ------------------------------------------------------------------------------------------------------------- through the glass

def bend(d, n, eta):
    """Snell: `n` is the surface's normal, against the ray."""
    ci = -(d * n).sum(1)
    k = 1 - eta * eta * (1 - ci * ci)
    return eta * d + (eta * ci - np.sqrt(np.clip(k, 0, 1)))[:, None] * n


def _unit(a):
    return a / np.maximum(np.linalg.norm(a, axis=-1, keepdims=True), 1e-12)


class Glass:
    """One TV's panel: where a point in the pool is seen on the TV, by real rays (air to water through the curved acrylic; its thickness is left out).

    The picture is the standing viewer's (`pane`, whose eye is `window.stand` in front of the TV), and the panel's mouth is the TV's face. `gc`: this
    window's place in the pool: its x, the height the pool's numbers are from (`window.middle`), the near wall."""

    def __init__(self, pane: dict, window: dict):
        ll, lr, ul = (np.asarray(pane[k], float) for k in ("ll", "lr", "ul"))
        self.pane, self.eye, self.w = pane, np.asarray(pane["eye"], float), window
        self.width, self.mid = float(np.linalg.norm(lr - ll)), (lr + ul) / 2
        self.half = (self.width / 2, float(np.linalg.norm(ul - ll)) / 2)
        assert abs(ll[2]) < 1e-6 and self.eye[2] > 0, "the panes lie in z = 0"
        self.gc = np.array([self.mid[0], ring_middle(window), -window["rim_deep"]])

    def surface(self, xy):
        """The glass over places (x, y) on the TV's face, room metres: (the points, their normals into the water, r)."""
        z, zx, zy, r = panel(self.w, xy[:, 0] - self.mid[0], xy[:, 1] - self.mid[1], self.half)
        return np.stack([xy[:, 0], xy[:, 1], z - self.w["rim_deep"]], 1), _unit(np.stack([zx, zy, -np.ones_like(z)], 1)), r

    def ray(self, o2):
        """From places on the TV: (those places, where each ray leaves the glass, its way on in the water)."""
        o = np.concatenate([o2, np.zeros((len(o2), 1))], 1)
        d = _unit(o - self.eye)
        g, n, _ = self.surface(self._march(o, d)[:, :2])
        return o, g, bend(d, -n, 1 / N_WATER)

    def _march(self, o, d):
        """Along rays from places `o` on the TV's face, way `d`: where each meets the glass (the panel's z is under 0 inside the mouth, 0 beyond)."""
        t = np.zeros(len(o))
        for _ in range(12):
            p = o + t[:, None] * d
            g, n, _ = self.surface(p[:, :2])
            slope = d[:, 2] + (n[:, 0] * d[:, 0] + n[:, 1] * d[:, 1]) / np.minimum(n[:, 2], -1e-6)
            t = np.maximum(t - (p[:, 2] - g[:, 2]) / np.minimum(slope, -1e-3), 0)
        return o + t[:, None] * d

    def fermat(self, P, rounds=6):
        """For points in the pool: where on the glass the light from each to the eye goes through (x, y), the shortest way in time. Newton's steps from where
        the straight line meets the glass, each halved while it makes the way longer (the flat middle would throw it out to the steep edge)."""
        E, P = self.eye, np.asarray(P, float)
        o = E + (P - E) * (E[2] / (E[2] - P[:, 2]))[:, None]                # the straight line through the TV's face
        xy = self._inside(self._march(o, _unit(P - E))[:, :2])

        def time(xy):
            g, _, _ = self.surface(xy)
            return np.linalg.norm(g - E, axis=1) + N_WATER * np.linalg.norm(g - P, axis=1)

        def grad(xy):
            g, _, _ = self.surface(xy)
            _, zx, zy, _ = panel(self.w, xy[:, 0] - self.mid[0], xy[:, 1] - self.mid[1], self.half)
            u = _unit(g - E) + N_WATER * _unit(g - P)
            return np.stack([u[:, 0] + u[:, 2] * zx, u[:, 1] + u[:, 2] * zy], 1)

        h = 1e-3
        for _ in range(rounds):
            g0, t0 = grad(xy), time(xy)
            hx, hy = ((grad(xy + np.array(dv) * h) - g0) / h for dv in ((1, 0), (0, 1)))
            a, b, c = hx[:, 0], .5 * (hx[:, 1] + hy[:, 0]), hy[:, 1]
            det = a * c - b * b
            newton = (a > 0) & (det > 1e-9)
            det = np.where(newton, det, 1.0)
            step = np.where(newton[:, None], -np.stack([(c * g0[:, 0] - b * g0[:, 1]) / det, (a * g0[:, 1] - b * g0[:, 0]) / det], 1), -.05 * g0)
            step *= np.minimum(1.0, .15 / np.maximum(np.linalg.norm(step, axis=1), 1e-12))[:, None]
            k = np.ones(len(xy))
            for _ in range(4):
                worse = time(self._inside(xy + step * k[:, None])) > t0
                k = np.where(worse, k * .5, k)
            xy = self._inside(xy + step * k[:, None])
        return xy

    def _inside(self, xy):
        """Places kept on the glass: a place beyond its edge is brought back along its own line from the middle."""
        _, _, _, r = panel(self.w, xy[:, 0] - self.mid[0], xy[:, 1] - self.mid[1], self.half)
        k = np.minimum(1.0, .999 / np.maximum(r, 1e-9))
        return self.mid[:2] + (xy - self.mid[:2]) * k[:, None]

    def seen(self, P, start=None, rounds=6, full=False):
        """For points in the pool: (where a flat picture through the pane must have them to draw them where the glass shows them, which are seen); with
        `full`, also the place on the TV's surface (x, y). The same as the engine's penguins_lens.hlsl does to every point it draws."""
        P = np.asarray(P, float)
        xy = self.fermat(P, rounds)
        g, n, r = self.surface(xy)
        d_in = _unit(g - self.eye)
        out = bend(d_in, -n, 1 / N_WATER)
        miss = np.linalg.norm(np.cross(P - g, out), axis=1)
        ok = (r < .995) & (miss < .01 + .01 * np.linalg.norm(P - g, axis=1)) & (np.einsum("ei,ei->e", P - g, out) > 0)
        far = np.linalg.norm(g - self.eye, axis=1) + np.linalg.norm(P - g, axis=1)
        V = self.eye + d_in * far[:, None]
        o2 = self.eye[:2] + (g[:, :2] - self.eye[:2]) * (self.eye[2] / (self.eye[2] - g[:, 2]))[:, None]
        return (V, ok, o2) if full else (V, ok)

    def on_tv(self, P):
        """(place on the TV from its lower left corner, metres; metres of water between the glass's middle and the thing; whether the glass shows it)."""
        P = np.asarray(P, float)
        _, ok, o2 = self.seen(P, full=True)
        ok &= (np.abs(o2[:, 0] - self.mid[0]) < self.half[0] - self.w["seal"]) & (np.abs(o2[:, 1] - self.mid[1]) < self.half[1] - self.w["seal"])
        front = np.array([self.mid[0], self.mid[1], -self.w["rim_deep"] - self.w["depth"]])
        return o2 - (self.mid[:2] - np.array(self.half)), np.linalg.norm(P - front, axis=1), ok
