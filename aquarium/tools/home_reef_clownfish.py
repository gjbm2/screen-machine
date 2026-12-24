"""home-reef: the ocellaris clownfish (Amphiprion ocellaris) as a shape and a skin, cut where the motion moves it.

The outline, the fins with their rays, the eye and the painted maps come from the reef's fish generator (aquarium/tools/assets_fish_shape.py
and assets_surface.py: called, not edited) with this file's own recipe, measured on photographs 9 to 16 of the hero sheet (iNaturalist
205281410, 1531121, 190552552, 381910764, 292286450, 212234275, 407627746, 255661195) and on the view's film.

    from aquarium.tools import home_reef_clownfish as C
    fish = C.Fish()                                  # built once and kept in ~/.cache/sm-aquarium-film
    P = fish.posed(L, line, fins)                    # the motion's body now: Spine.line() of one fish and Clown.fin[i] (body frame, metres)
    P = fish.rest(L)                                 # straight, the side fins as the photographs have them
    skin = fish.skin()                               # for aquarium/tools/scene_film.py

The mesh's own frame (lengths; snout to the tail's tip = 1): nose -Z, back +Y, the fish's right +X, z = s - 0.5 with s from the snout.
What the motion moves: the body, the eye, the back, anal, tail and belly fins lie along the spine's middle line by their `s` (one bone
chain, or the reef's bend in the shader); each side fin is a fan hinged on the flank (`part` 5): its root, the way it points and its chord
come from the motion every tick, and each of its vertices knows its ray (`fan` 0 the upper ray .. 1 the lower) and how far out it is.
"""
from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import numpy as np

PARTS = ("body", "eye", "dorsal", "anal", "tail", "pectoral", "pelvic")
SPREAD = .62                                    # radians: half the side fin's fan, as the motion draws it
BASE = .060                                     # the side fin's root on the flank, top to bottom, lengths
PX = 1024


def recipe():
    """The outline and the paint. Round 1: the reef's own ocellaris, with a finer mesh (it was made to be seen at three metres)."""
    from aquarium.tools.assets_fish_cast import CAST
    shape, colour, iris = CAST["clownfish"]()
    return replace(shape, detail=1.5), colour, iris


def _build(px=PX):
    from aquarium.tools.assets_fish_shape import parts
    from aquarium.tools.assets_gltf import srgb_to_linear
    from aquarium.tools.assets_surface import bake, frame, pack
    shape, colour, iris = recipe()
    ps = parts(shape, colour, iris, seed=3)
    density = pack(ps, px, px)
    base, normal, orm = bake(ps, px, px)
    out = {k: [] for k in ("verts", "normals", "uv", "mask", "part", "side", "face", "fan", "reach", "thick")}
    faces, count = [], 0
    for p in ps:
        nu, nv = p.cells
        U, V = np.meshgrid(np.linspace(0, 1, nu + 1), np.linspace(0, 1, nv + 1))
        P, _, _, Nn = frame(p, U, V)
        lift = np.broadcast_to(np.asarray(p.paint(U, V, P).height, float), U.shape)[..., None] * p.displace
        x, y, pw, ph = p.rect
        uv = np.stack([(x + U * pw) / px, (y + V * ph) / px], -1)
        mask = np.stack([np.broadcast_to(np.asarray(m, float), U.shape) for m in p.mask(U, V)], -1)
        fan, reach = np.zeros(U.shape), np.zeros(U.shape)
        if p.name == "pectoral":                           # a = V runs down the root, b = U out along a ray
            fan = V
            reach = np.linalg.norm(P - frame(p, np.zeros_like(U), V)[0], axis=-1)
        t = p.thick(U, V)[..., None] if p.thick is not None else None
        sides = [(P + Nn * lift, Nn, False, 0.0)] if t is None else [(P + Nn * t, Nn, False, 1.0), (P - Nn * t, -Nn, True, -1.0)]
        i = np.arange((nv + 1) * (nu + 1)).reshape(nv + 1, nu + 1)
        a, b, c, d = i[:-1, :-1].ravel(), i[:-1, 1:].ravel(), i[1:, 1:].ravel(), i[1:, :-1].ravel()
        f0 = np.concatenate([np.stack([a, d, c], -1), np.stack([a, c, b], -1)])
        for Q, M, flip, face in sides:
            for mirror in ((1.0, -1.0) if p.mirror else (1.0,)):
                r = np.array([mirror, 1.0, 1.0])
                q = (Q * r).reshape(-1, 3)
                f = f0[:, ::-1] if (flip != (mirror < 0)) else f0
                area = np.linalg.norm(np.cross(q[f[:, 1]] - q[f[:, 0]], q[f[:, 2]] - q[f[:, 0]]), axis=1)
                faces.append(f[area > 1e-12] + count)
                n = len(q)
                out["verts"].append(q), out["normals"].append((M * r).reshape(-1, 3)), out["uv"].append(uv.reshape(-1, 2)), out["mask"].append(mask.reshape(-1, 3))
                out["part"].append(np.full(n, PARTS.index(p.name))), out["side"].append(np.full(n, -mirror))       # built on the left (-1), mirrored to the right
                out["face"].append(np.full(n, face)), out["fan"].append(fan.ravel()), out["reach"].append(reach.ravel())
                out["thick"].append(np.zeros(n) if t is None else np.broadcast_to(t[..., 0], U.shape).ravel())
                count += n
    lin = lambda im: srgb_to_linear(np.asarray(im.convert("RGB"), np.float32) / 255).astype(np.float32)
    return {**{k: np.concatenate(v) for k, v in out.items()}, "faces": np.concatenate(faces), "base": lin(base), "base_srgb": np.asarray(base.convert("RGB")),
            "normal": np.asarray(normal.convert("RGB")), "orm": np.asarray(orm.convert("RGB")), "density": np.array(density)}


class Fish:
    def __init__(self, px=PX):
        from aquarium.tools import assets_fish_cast, assets_fish_shape, assets_surface, scene_film as F
        d = F.kept(f"home_reef_clownfish_{px}", lambda: _build(px), __file__, assets_fish_cast.__file__, assets_fish_shape.__file__, assets_surface.__file__)
        self.__dict__.update(d)
        self.s = np.clip(self.verts[:, 2] + .5, 0, 1)
        self.pect = self.part == PARTS.index("pectoral")

    def rest(self, metres):
        """Straight, in its own frame (nose -Z), metres."""
        return self.verts * metres

    def posed(self, metres, line, fins):
        """In the motion's body frame, metres (multiply by the body's R and add its X for the tank). `line`: Spine.line() of this fish (five
        arrays on Spine.GRID); `fins`: Clown.fin[i], (2, 3, 3): each side fin's root, the way it points, its chord."""
        from aquarium.service.world import swim as W
        x, y, z, a, e = (np.interp(self.s, W.Spine.GRID, q) for q in line)
        across = np.stack([np.cos(a), np.zeros_like(a), -np.sin(a)], 1)
        up = np.stack([-np.sin(a) * np.sin(e), np.cos(e), -np.cos(a) * np.sin(e)], 1)
        P = (np.stack([x, y, z], 1) + self.verts[:, :1] * across + self.verts[:, 1:2] * up) * metres
        for k, side in ((0, -1.0), (1, 1.0)):
            m = self.pect & (self.side == side)
            root, d, chord = fins[k]
            phi = SPREAD * (1 - 2 * self.fan[m])
            ray = np.cos(phi)[:, None] * d + np.sin(phi)[:, None] * chord
            n = np.cross(d, chord) * side
            P[m] = (root + chord * ((.5 - self.fan[m]) * BASE * metres)[:, None] + ray * (self.reach[m] * metres)[:, None]
                    + n * (self.face[m] * self.thick[m] * metres)[:, None])
        return P

    def skin(self):
        return _Skin(self)


class _Skin:
    half, length, across = .5, 1.0, np.zeros(1, np.int64)

    def __init__(self, fish):
        self.maps, self.relief = fish.base[None].astype(np.float64), np.zeros((1,) + fish.base.shape[:2])
        n = len(fish.verts)
        self.mesh = {"points": fish.verts.copy(), "faces": fish.faces.astype(np.int64), "flat": np.stack([fish.uv[:, 0] - .5, fish.uv[:, 1]], 1),
                     "skin": np.zeros(n, np.int64), "colours": np.full((n, 3), .3)}


def straight():
    """A straight middle line on Spine.GRID, for a fish that is not moving (the pivot at the motion's place)."""
    from aquarium.service.world import swim as W
    from aquarium.tools import home_reef_motion as M
    g = W.Spine.GRID
    zero = np.zeros_like(g)
    return zero, zero, g - M.PIVOT, zero, zero
