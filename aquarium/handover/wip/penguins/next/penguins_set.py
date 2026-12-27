"""The penguins' pool: its numbers (aquarium/scene/penguins.json, `set` and `window`) as a floor, as solids for the birds, and as what a round window shows.

One pool behind the wall, a window for each TV: London Zoo's underwater viewing bubble, an acrylic hemisphere that bulges out into the pool, seen from its hollow
side (aquarium/handover/penguins.md, "The window, 27 Dec"). Metres; x to the viewer's right, 0 midway between the TVs; y up, 0 the TVs' middle; the TV's
surface is z = 0 and the pool lies behind it. In the file, heights are from the glass's middle and `out` is metres out from the pool's near wall.
"""
from __future__ import annotations

import numpy as np

from aquarium.service.world import solids as SO

ASPECT = 9 / 16
N_WATER = 1.333


def ss(x, a, b):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def panes_of(scene: dict) -> dict:
    """Each TV's window by the eye the picture is drawn for: somebody standing in front of it (`window.stand`; the engine's own camera is `eye`, closer)."""
    from aquarium.service import panes
    e = scene["eye"]
    return panes.panes(scale=1.0, eye_back=scene["window"].get("stand", e["back"]), eye_drop=e["drop"], strength=e["strength"])


def ring_middle(window: dict, mid_y: float = 0.0, width: float = 1.65) -> float:
    """The height of the glass's middle in the pool (room metres): the pool's surface less `set.level`, written as `window.middle`."""
    return float(window["middle"])


def outer(window: dict) -> float:
    """The radius of the whole round window as the room sees it: the glass, the acrylic's flange, the ochre lip."""
    return window["ring"] / 2 + window["flange"] + window["lip"]


def away(window: dict, tall: float) -> float:
    """How far the standing eye is from the bubble's mouth for the whole round window to take `fill` of a TV `tall` high."""
    return 2 * outer(window) * window["stand"] / (window["fill"] * tall)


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
        """The middle of each bubble's mouth, in the pool's near wall; `middles`: the x of each TV's middle."""
        return [np.array([x, self.gy, -self.deep]) for x in middles]

    def domes(self, middles) -> list[np.ndarray]:
        """The front of each window's glass, as far out as the bubble reaches: what a bird comes to look into."""
        reach = self.w["bulge"] * self.w["glass"] / 2
        return [b - np.array([0, 0, reach]) for b in self.bases(middles)]

    def solids(self, middles) -> SO.Set:
        """The pool as the birds meet it. Room 0: the pool, open above. Room 1: ashore, where a standing bird meets nothing. `what`: 1 rock, 2 the pipe, 3 a
        window's glass, which stands out into the water."""
        s, cell = self.s, .25
        x0, x1, z0, z1 = s["left"], s["right"], -(self.deep + s["far"]), -self.deep
        xs, zs = np.arange(x0, x1 + cell, cell), np.arange(z0, z1 + cell, cell)
        X, Z = np.meshgrid(xs, zs)
        out = [{"form": "ellipsoid", "at": c, "half": r, "what": 1} for c, r in self.rocks]
        c, r, h = self.pipe
        out.append({"form": "capsule", "from": c, "to": c + [0, h - r, 0], "radius": r, "what": 2})
        a = self.w["glass"] / 2
        if self.w["bulge"] > 0:
            out += [{"form": "ellipsoid", "at": g, "half": (a, a, self.w["bulge"] * a), "what": 3} for g in self.bases(middles)]
        return SO.make(rooms=[{"box": (x0, x1, None, self.top, z0, z1), "air": True, "bed": {"x0": x0, "z0": z0, "cell": cell, "h": self.floor(X, Z)}},
                              {"box": None, "air": True}], solids=out)


# ------------------------------------------------------------------------------------------------------------- through the glass

def bend(d, n, eta):
    """Snell: `n` is the surface's normal, against the ray."""
    ci = -(d * n).sum(1)
    k = 1 - eta * eta * (1 - ci * ci)
    return eta * d + (eta * ci - np.sqrt(np.clip(k, 0, 1)))[:, None] * n


def dome(o, d, gc, glass, bulge):
    """Where each ray down the bore meets the glass, and the way it goes on in the water. `gc` is the middle of the glass's flat base."""
    a = glass / 2
    if bulge <= 0:
        t = (gc[2] - o[:, 2]) / d[:, 2]
        n = np.broadcast_to(np.array([0, 0, 1.0]), d.shape)
    else:
        h = bulge * a
        rs = (a * a + h * h) / (2 * h)
        c = gc + np.array([0, 0, rs - h])                       # the sphere's middle: in front of the base unless a full hemisphere
        oc = o - c
        b = (oc * d).sum(1)
        t = -b + np.sqrt(np.clip(b * b - (oc * oc).sum(1) + rs * rs, 0, None))
        n = (c - (o + t[:, None] * d)) / rs
    return o + t[:, None] * d, bend(d, n, 1 / N_WATER)


def _unit(a):
    return a / np.maximum(np.linalg.norm(a, axis=-1, keepdims=True), 1e-12)


class Glass:
    """One TV's bubble: where a point in the pool is seen on the TV, by real rays (the hemisphere's bend, air to water).

    The picture is the standing viewer's (`pane`, whose eye is `window.stand` in front of the TV): the bubble's mouth stands `away()` from that eye, straight
    ahead, its middle on the line from the eye through the TV's middle, so the round window is centred and takes `fill` of the TV's height. In the pool the
    bubble is where the world has it (`gc`: its mouth's middle, `rim_deep` behind the TV, at `middle`); the picture's frame is the pool's moved by `shift`,
    and everything below works in the picture's frame (`_gc`, points less `shift`)."""

    def __init__(self, pane: dict, window: dict):
        ll, lr, ul = (np.asarray(pane[k], float) for k in ("ll", "lr", "ul"))
        self.pane, self.eye, self.w = pane, np.asarray(pane["eye"], float), window
        self.width, self.mid = float(np.linalg.norm(lr - ll)), (lr + ul) / 2
        assert abs(ll[2]) < 1e-6 and self.eye[2] > 0, "the panes lie in z = 0"
        self.away = away(window, self.width * ASPECT)
        drop = self.mid[1] - self.eye[1]
        self.gc = np.array([self.mid[0], ring_middle(window), -window["rim_deep"]])           # in the pool
        self.rc = np.array([self.mid[0], self.eye[1] + drop * self.away / self.eye[2]])      # the mouth's middle as the picture has it: centred on the TV
        self._gc = np.array([*self.rc, self.eye[2] - self.away])
        self.shift = self.gc - self._gc

    def ray(self, o2):
        """From places on the TV: (those places, where each ray leaves the glass, its way on in the water), in the picture's frame."""
        o = np.concatenate([o2, np.zeros((len(o2), 1))], 1)
        return o, *dome(o, _unit(o - self.eye), self._gc, self.w["glass"], self.w["bulge"])

    def body(self, P):
        """`seen` for the points of one body: solved in full for one in thirty, whose answers, as a smooth function of place, start the rest."""
        few = P[::30]
        V, ok, o2 = self.seen(few, full=True)
        if ok.sum() < 24:
            return self.seen(P)
        mid = few[ok].mean(0)
        terms = lambda Q: (lambda x, y, z: np.stack([0 * x + 1, x, y, z, x * x, y * y, z * z, x * y, y * z, z * x], 1))(*((Q - mid) / .3).T)      # noqa: E731
        fit = np.linalg.lstsq(terms(few[ok]), o2[ok], rcond=None)[0]
        return self.seen(P, terms(P) @ fit, 2)

    def seen(self, P, start=None, rounds=9, full=False):
        """For points in the pool: (where a flat picture through the pane must have them to draw them where the dome shows them, which are seen); with
        `full`, also the place on the TV's surface (x, y)."""
        P = np.asarray(P, float) - self.shift
        o2 = self.rc + (self.eye[:2] + (P[:, :2] - self.eye[:2]) * (self.eye[2] / (self.eye[2] - P[:, 2]))[:, None] - self.rc) * .55
        o2 = o2 if start is None else start

        def miss(o2):
            o, ph, dw = self.ray(o2)
            rel = P - ph
            along = np.einsum("ei,ei->e", rel, dw)
            return rel - along[:, None] * dw, o, ph, along

        e = 1e-3
        for _ in range(rounds):
            r0, _, _, _ = miss(o2)
            jx, jy = ((miss(o2 + np.array(d) * e)[0] - r0) / e for d in ((1, 0), (0, 1)))
            a, b, c = (jx * jx).sum(1), (jx * jy).sum(1), (jy * jy).sum(1)
            gx, gy = -(jx * r0).sum(1), -(jy * r0).sum(1)
            det = np.maximum(a * c - b * b, 1e-12)
            step = np.stack([(c * gx - b * gy) / det, (a * gy - b * gx) / det], 1)
            o2 = o2 + step * np.minimum(1.0, .15 / np.maximum(np.linalg.norm(step, axis=1), 1e-9))[:, None]
        r0, o, ph, along = miss(o2)
        ok = (np.linalg.norm(r0, axis=1) < .004 + .004 * along) & (along > 0) & np.isfinite(o2).all(1)
        way = _unit(o - self.eye)
        far = np.linalg.norm(o - self.eye, axis=1) + np.linalg.norm(ph - o, axis=1) + along
        V = self.eye + way * far[:, None]                                  # for a flat camera at the standing eye
        V[~ok] = self.eye + np.array([0, 0, 1.0])                          # behind the eye: its triangles are not drawn
        return (V, ok, o2) if full else (V, ok)

    def on_tv(self, P):
        """(place on the TV from its lower left corner, metres; metres of water between the dome's flat base and the thing; whether the glass shows it)."""
        P = np.asarray(P, float)
        _, ok, o2 = self.seen(P, full=True)
        wall = self.eye + (np.concatenate([o2, np.zeros((len(o2), 1))], 1) - self.eye) * ((self.eye[2] - self._gc[2]) / self.eye[2])      # where that sight line meets the mouth
        ok = ok & (np.linalg.norm(wall[:, :2] - self._gc[:2], axis=1) < self.w["glass"] / 2)                     # not cut off by the flange
        ok &= np.abs(o2[:, 1] - self.mid[1]) < self.width * ASPECT / 2                                            # nor by the TV's edge
        return o2 - (self.mid[:2] - [self.width / 2, self.width * ASPECT / 2]), np.linalg.norm(P - self.gc, axis=1), ok
