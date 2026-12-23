"""Modelled animals and corals as analytic surfaces: each part is a function P(u, v).

The same function gives the mesh (coarse grid) and the maps (one sample a texel), so fine relief costs no triangles: a part's
painter returns a height in metres and the normal map is that height's gradient on the surface.

UV: u runs right in the image, v runs down. Normal maps are glTF's (green up).
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

import numpy as np
from PIL import Image

from aquarium.tools.assets_gltf import image, linear_to_srgb

EPS = 1e-9


def unit(a: np.ndarray) -> np.ndarray:
    return a / np.maximum(np.linalg.norm(a, axis=-1, keepdims=True), EPS)


@dataclass
class Skin:
    """What a painter returns for every texel. albedo is linear; height is metres outward."""
    albedo: np.ndarray
    rough: np.ndarray | float = 0.6
    metal: np.ndarray | float = 0.0
    height: np.ndarray | float = 0.0
    occlusion: np.ndarray | float = 1.0
    alpha: np.ndarray | float = 1.0


@dataclass
class Part:
    name: str
    surf: Callable[[np.ndarray, np.ndarray], np.ndarray]                  # (u, v) in 0..1 -> (..., 3) metres
    paint: Callable[[np.ndarray, np.ndarray, np.ndarray], Skin]           # (u, v, P) -> Skin
    cells: tuple[int, int]                                                # mesh cells along u and v
    size: tuple[float, float]                                             # metres along u and v, for the share of the atlas
    mask: Callable[[np.ndarray, np.ndarray], tuple] = lambda u, v: (0.0, 0.0, 0.0)    # vertex colour R, G, B
    normal: Callable[[np.ndarray, np.ndarray, np.ndarray], np.ndarray] | None = None  # correct the normals (poles, seams)
    thick: Callable[[np.ndarray, np.ndarray], np.ndarray] | None = None   # half thickness: the part is a two-sided sheet
    mirror: bool = False                                                  # also draw it reflected in x, on the same texels
    detail: float = 1.0                                                   # texel density relative to the rest
    displace: float = 1.0                                                 # how much of the painter's height moves the mesh
    rect: tuple[int, int, int, int] | None = None                         # x, y, w, h in texels: set by pack()


def frame(part: Part, u: np.ndarray, v: np.ndarray):
    """(P, Pu, Pv, N): the surface, its derivatives and its outward normal (or the front of a sheet)."""
    d = 2e-4
    P = part.surf(u, v)
    ua, ub, va, vb = np.maximum(u - d, 0), np.minimum(u + d, 1), np.maximum(v - d, 0), np.minimum(v + d, 1)
    Pu = (part.surf(ub, v) - part.surf(ua, v)) / (ub - ua)[..., None]
    Pv = (part.surf(u, vb) - part.surf(u, va)) / (vb - va)[..., None]
    N = unit(np.cross(Pv, Pu))
    if part.normal is not None:
        N = unit(part.normal(u, v, N))
    return P, Pu, Pv, N


def pack(parts: list[Part], w: int, h: int, pad: int = 6) -> float:
    """Shelf-pack the parts at one texel density, the largest that fits. Returns texels a metre."""
    order = sorted(parts, key=lambda p: -p.size[1] * p.detail)

    def place(density: float) -> bool:
        x = y = shelf = 0
        for p in order:
            pw, ph = (max(8, int(s * p.detail * density)) for s in p.size)
            if pw + 2 * pad > w:
                return False
            if x + pw + 2 * pad > w:
                x, y, shelf = 0, y + shelf, 0
            if y + ph + 2 * pad > h:
                return False
            p.rect = (x + pad, y + pad, pw, ph)
            x, shelf = x + pw + 2 * pad, max(shelf, ph + 2 * pad)
        return True

    lo, hi = 1.0, 1e6
    for _ in range(50):
        mid = (lo * hi) ** 0.5
        lo, hi = (mid, hi) if place(mid) else (lo, mid)
    place(lo)
    return lo


def _height_normal(Pu, Pv, N, height, w, h):
    """Tangent-space normal of a height field on the surface, for the frame a tangent generator builds from the UVs."""
    hu, hv = np.gradient(height, axis=1) * w, np.gradient(height, axis=0) * h
    E, F, G = (np.sum(a * b, -1) for a, b in ((Pu, Pu), (Pu, Pv), (Pv, Pv)))
    det = np.maximum(E * G - F * F, 1e-12)
    grad = ((G * hu - F * hv) / det)[..., None] * Pu + ((E * hv - F * hu) / det)[..., None] * Pv
    T = unit(Pu - N * np.sum(Pu * N, -1, keepdims=True))
    B = np.cross(N, T)
    B = np.where(np.sum(B * Pv, -1, keepdims=True) > 0, -B, B)
    slope = np.stack([-np.sum(grad * T, -1), -np.sum(grad * B, -1)], -1)
    slope = slope / np.maximum(1.0, np.linalg.norm(slope, axis=-1, keepdims=True) / 3.0)     # 72 degrees at most
    return unit(np.concatenate([slope, np.ones(slope.shape[:-1] + (1,))], -1))


def bake(parts: list[Part], w: int, h: int, alpha: bool = False, ground=(0.3, 0.3, 0.3)) -> tuple[Image.Image, Image.Image, Image.Image]:
    """Base colour, normal and ORM images of the packed parts."""
    base = np.ones((h, w, 4), np.float32) * np.array([*ground, 1.0], np.float32)
    nrm = np.zeros((h, w, 3), np.float32) + np.array([0, 0, 1], np.float32)
    orm = np.zeros((h, w, 3), np.float32) + np.array([1, 0.6, 0], np.float32)
    for p in parts:
        x, y, pw, ph = p.rect
        bleed = 5                                          # clamp the edge outwards so mips do not pick up the ground
        cols = np.clip((np.arange(-bleed, pw + bleed) + 0.5) / pw, 0, 1)
        rows = np.clip((np.arange(-bleed, ph + bleed) + 0.5) / ph, 0, 1)
        U, V = np.meshgrid(cols, rows)
        P, Pu, Pv, N = frame(p, U, V)
        s = p.paint(U, V, P)
        at = (slice(y - bleed, y + ph + bleed), slice(x - bleed, x + pw + bleed))
        base[at] = np.concatenate([s.albedo, np.broadcast_to(np.asarray(s.alpha, float), U.shape)[..., None]], -1)
        nrm[at] = _height_normal(Pu, Pv, N, np.broadcast_to(np.asarray(s.height, float), U.shape), pw, ph)
        for k, a in enumerate((s.occlusion, s.rough, s.metal)):
            orm[at][..., k] = a
    rgb = linear_to_srgb(base[..., :3])
    colour = image(np.concatenate([rgb, base[..., 3:]], -1)) if alpha else image(rgb)
    return colour, image(nrm * 0.5 + 0.5), image(orm)


def mesh(parts: list[Part], w: int, h: int) -> dict[str, np.ndarray]:
    """verts, faces, normals, uv, colours of the packed parts."""
    out = {k: [] for k in ("verts", "faces", "normals", "uv", "colours")}
    count = 0

    def add(P, N, uv, colour, nu, nv, flip):
        nonlocal count
        i = np.arange((nv + 1) * (nu + 1)).reshape(nv + 1, nu + 1)
        a, b, c, d = i[:-1, :-1].ravel(), i[:-1, 1:].ravel(), i[1:, 1:].ravel(), i[1:, :-1].ravel()
        f = np.concatenate([np.stack([a, d, c], -1), np.stack([a, c, b], -1)])
        f = f[:, ::-1] if flip else f
        q = P.reshape(-1, 3)
        area = np.linalg.norm(np.cross(q[f[:, 1]] - q[f[:, 0]], q[f[:, 2]] - q[f[:, 0]]), axis=1)
        out["faces"].append(f[area > 1e-12] + count)
        for k, val in (("verts", P), ("normals", N), ("uv", uv), ("colours", colour)):
            out[k].append(val.reshape(-1, val.shape[-1]))
        count += len(q)

    for p in parts:
        nu, nv = p.cells
        U, V = np.meshgrid(np.linspace(0, 1, nu + 1), np.linspace(0, 1, nv + 1))
        P, _, _, N = frame(p, U, V)
        lift = np.broadcast_to(np.asarray(p.paint(U, V, P).height, float), U.shape)[..., None] * p.displace
        x, y, pw, ph = p.rect
        uv = np.stack([(x + U * pw) / w, (y + V * ph) / h], -1)
        colour = np.stack([np.broadcast_to(np.asarray(m, float), U.shape) for m in (*p.mask(U, V), 1.0)], -1)
        sides = [(P + N * lift, N, False)]
        if p.thick is not None:
            t = p.thick(U, V)[..., None]
            sides = [(P + N * t, N, False), (P - N * t, -N, True)]
        for Q, M, flip in sides:
            add(Q, M, uv, colour, nu, nv, flip)
            if p.mirror:
                r = np.array([-1.0, 1.0, 1.0])
                add(Q * r, M * r, uv, colour, nu, nv, not flip)
    return {k: np.concatenate(v) for k, v in out.items()}
