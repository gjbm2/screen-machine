"""The water's ambient light map and the sand floor, shared by both renderers.

ambient: an equirectangular radiance map (Radiance .hdr) of the light arriving from every direction at reef depth,
in units where the sun's irradiance is 1. Down-welling light is brightest inside Snell's window (the sky squeezed
into a 48.6-degree cone), falls to the water's own glow at the horizon and is dim looking down. The sun itself is
the scene's directional light, not in this map.

sand: a 64 m square of seabed, gently rippled, UVs tiled every 2 m, textured with Poly Haven's coast_sand_01.

ground: two 2K tiles, 2 m a side, for anything that wants scanned ground: reef_sand (coral sand with drifts of coral gravel) and
live_rock (dead framework under turf and crusts of coralline algae, no bare rock). Scanned relief, colours from measured reefs.

    ~/.venvs/sm-aquarium/bin/python -m aquarium.tools.make_environment
"""
from __future__ import annotations

import math

import numpy as np
import trimesh
from PIL import Image
from scipy.ndimage import gaussian_filter

from aquarium.tools import noise as N
from aquarium.tools.assets_gltf import image, linear_to_srgb, srgb_to_linear
from aquarium.tools.common import assets

# Relative to the sun's irradiance (1). Starting values, tuned by eye against the reference photos.
ZENITH = np.array([0.10, 0.36, 0.42])
HORIZON = np.array([0.012, 0.075, 0.095])
NADIR = np.array([0.002, 0.012, 0.018])
SNELL = math.radians(48.6)


def write_hdr(path, img: np.ndarray) -> None:
    """Radiance RGBE, flat (uncompressed scanlines)."""
    h, w, _ = img.shape
    m = img.max(axis=-1)
    e = np.ceil(np.log2(np.maximum(m, 1e-32)))
    scale = np.where(m > 1e-32, 256.0 / np.power(2.0, e), 0)
    rgbe = np.zeros((h, w, 4), np.uint8)
    rgbe[..., :3] = np.clip(img * scale[..., None], 0, 255).astype(np.uint8)
    rgbe[..., 3] = np.where(m > 1e-32, e + 128, 0).astype(np.uint8)
    with open(path, "wb") as f:
        f.write(b"#?RADIANCE\nFORMAT=32-bit_rle_rgbe\n\n" + f"-Y {h} +X {w}\n".encode())
        f.write(rgbe.tobytes())


def ambient() -> None:
    w, h = 1024, 512
    lon = (np.arange(w) + 0.5) / w * 2 * math.pi
    lat = math.pi / 2 - (np.arange(h) + 0.5) / h * math.pi
    LON, LAT = np.meshgrid(lon, lat)
    zen = math.pi / 2 - LAT                              # angle from straight up
    up = np.clip(np.sin(LAT), 0, 1)[..., None]
    down = np.clip(-np.sin(LAT), 0, 1)[..., None]
    inside = 1 - np.clip((zen - SNELL * 0.85) / (SNELL * 0.3), 0, 1)
    sky = ZENITH * (0.55 + 0.45 * np.cos(np.minimum(zen, SNELL) / SNELL * math.pi / 2))[..., None]
    above = HORIZON + (sky - HORIZON) * inside[..., None] + (HORIZON * 1.8 - HORIZON) * (up * (1 - inside[..., None]))
    below = HORIZON + (NADIR - HORIZON) * np.power(down, 0.6)
    img = np.where(LAT[..., None] >= 0, above, below)
    out = assets() / "environment"
    out.mkdir(parents=True, exist_ok=True)
    write_hdr(out / "water_ambient.hdr", img.astype(np.float32))
    print("ambient", img.min(), img.max())


def sand() -> None:
    size, n, tile = 64.0, 321, 2.0
    g = np.linspace(-size / 2, size / 2, n)
    X, Z = np.meshgrid(g, g)
    p = np.stack([X / 6, np.zeros_like(X), Z / 6], -1)
    H = 0.22 * N.fbm(p, 4, 11) + 0.05 * N.fbm(p * 4, 2, 12)
    V = np.stack([X, H, Z], -1).reshape(-1, 3)
    uv = np.stack([X / tile, Z / tile], -1).reshape(-1, 2)
    idx = np.arange(n * n).reshape(n, n)
    a, b, c, d = idx[:-1, :-1], idx[:-1, 1:], idx[1:, 1:], idx[1:, :-1]
    F = np.concatenate([np.stack([a, c, b], -1).reshape(-1, 3), np.stack([a, d, c], -1).reshape(-1, 3)])
    m = trimesh.Trimesh(V, F, process=False)
    if m.face_normals[:, 1].mean() < 0:
        F = F[:, ::-1]
        m = trimesh.Trimesh(V, F, process=False)
    src = assets() / "sand"
    mat = trimesh.visual.material.PBRMaterial(
        name="sand", baseColorTexture=Image.open(src / "coast_sand_01_diff_2k.jpg"),
        metallicRoughnessTexture=Image.open(src / "coast_sand_01_arm_2k.jpg"),
        occlusionTexture=Image.open(src / "coast_sand_01_arm_2k.jpg"),
        normalTexture=Image.open(src / "coast_sand_01_nor_gl_2k.jpg"), metallicFactor=0.0, roughnessFactor=1.0)
    m = trimesh.Trimesh(V, F, vertex_normals=m.vertex_normals, visual=trimesh.visual.TextureVisuals(uv=uv, material=mat),
                        process=False)
    out = assets() / "environment"
    out.mkdir(parents=True, exist_ok=True)
    m.export(out / "sand.glb")
    np.save(out / "sand_height.npy", np.stack([X, H, Z], -1).astype(np.float32))
    print("sand", len(F), "tris")


CORAL_SAND, TURF, CORALLINE, FILM = (.565, .448, .327), (.215, .163, .088), (.193, .077, .069), (.447, .373, .245)      # measured, linear


def patches(size: float, seed: int, n: int = 2048) -> np.ndarray:
    """Soft random patches about `size` (a share of the tile) across, that tile; mean 0, deviation 1."""
    small = gaussian_filter(np.random.default_rng(seed).normal(size=(256, 256)), size * 128, mode="wrap")
    big = np.asarray(Image.fromarray(np.pad(small, 8, mode="wrap").astype("f4")).resize((n + n // 16,) * 2, Image.BICUBIC))[n // 32:-n // 32, n // 32:-n // 32]
    return (big - big.mean()) / big.std()


def scan(name: str):
    """A scanned ground: (its own light and dark with the broad tone taken out, height 0..1, normals, occlusion and roughness)."""
    load = lambda k: np.asarray(Image.open(assets() / "sand" / f"{name}_{k}_2k.jpg").convert("RGB"), np.float32) / 255
    y = srgb_to_linear(load("diff")) @ np.array([.2126, .7152, .0722])
    detail = y / np.maximum(gaussian_filter(y, 90, mode="wrap"), .01)
    h = load("disp")[..., 0]
    lo, hi = np.percentile(h, [1, 99])
    return np.clip(detail / detail.mean(), .25, 2), np.clip((h - lo) / (hi - lo), 0, 1), load("nor_gl") * 2 - 1, load("arm")


def ground() -> None:
    step, wide = N.smoothstep, lambda a: a[..., None]
    out = assets() / "environment"

    def save(name, base, normal, ao, rough):
        normal = normal / np.linalg.norm(normal, axis=-1, keepdims=True)
        for k, im in (("base", image(linear_to_srgb(base))), ("normal", image(normal * .5 + .5)), ("orm", image(np.stack([ao, rough, 0 * ao], -1)))):
            im.save(out / f"{name}_{k}.jpg", quality=93)
        print(name, "mean albedo", base.reshape(-1, 3).mean(0).round(3))

    fine, _, fine_n, fine_arm = scan("coast_sand_01")
    bits, bits_h, bits_n, bits_arm = scan("coral_gravel")
    drift = step(-.1, .5, patches(.045, 4) * .35 - .55 + bits_h * .9)                     # gravel gathers in drifts, its tallest bits first
    base = np.asarray(CORAL_SAND) * wide(fine ** .8) * (1 - wide(drift)) + np.asarray((.50, .41, .29)) * wide(bits ** .7) * wide(drift)
    base = base * np.asarray(CORAL_SAND) / base.reshape(-1, 3).mean(0)
    save("reef_sand", base, fine_n * (1 - wide(drift)) + bits_n * wide(drift), fine_arm[..., 0] * (1 - drift) + bits_arm[..., 0] * drift, .92 - .12 * drift)

    d, h, n, arm = scan("coral_ground_02")
    fuzz = gaussian_filter(np.random.default_rng(3).normal(size=h.shape), 1.6, mode="wrap")
    fuzz /= fuzz.std()
    crust = step(.15, .55, patches(.05, 8) * .45 + (.55 - h) * .7)                      # coralline likes the shade, turf the lit tops
    film = step(1.2, 2.0, patches(.03, 9) + .6 * h) * .6 * (1 - crust)
    turf = (1 - crust) * (1 - film)
    base = np.asarray(TURF) * wide(turf * (1 + .22 * fuzz)) + np.asarray(CORALLINE) * wide(crust * (1 + .10 * fuzz + .18 * patches(.02, 10))) + np.asarray(FILM) * wide(film)
    base = np.clip(base * wide(d ** .9 * (.62 + .5 * h)), .004, .8)
    gy, gx = np.gradient(fuzz)
    n = n + np.stack([-gx, gy, 0 * gx], -1) * wide(turf) * .30
    save("live_rock", base, n, arm[..., 0] * (.6 + .4 * h), .93 - .25 * crust)


def main() -> None:
    ambient()
    sand()
    ground()


if __name__ == "__main__":
    main()
