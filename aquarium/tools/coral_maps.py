"""Textures as the card should hold them. For a scanned coral one instead of three: its relief and its fine light and dark, with the colour left out.

The scans' atlases are thousands of small scraps, light ones beside dark ones. Seen from across the reef a texture is read through its
smaller copies, where neighbours on the sheet run together, and the colony breaks up into square blocks. So the broad tone is taken out scrap by
scrap (it is in the mesh's vertex colours: B how shut in, G growing), and borders and gaps fade to nothing: whatever runs together is then
the same grey. The colony's colour is its own, an instance's numbers (layout.py, `paint`).

  r, g   the normal's x and y (glTF's: green up), halved and offset
  b      the detail over its surroundings, halved: .5 is the mean
"""
from __future__ import annotations

import os
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from scipy.ndimage import distance_transform_edt, gaussian_filter
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components

CLASSES = 6                  # scraps share this many layers, so that two that touch are nearly always blurred apart


def write(im: Image.Image, path: Path) -> None:
    """Whole or not at all: another builder's command may be preparing the same scene."""
    tmp = path.with_name(f"{path.stem}.{os.getpid()}.tmp")
    im.save(tmp, format="PNG")
    os.replace(tmp, path)


def attribute(js: dict, data: bytes, i: int) -> np.ndarray:
    a = js["accessors"][i]
    v = js["bufferViews"][a["bufferView"]]
    dtype = {5126: "<f4", 5125: "<u4", 5123: "<u2", 5121: "u1"}[a["componentType"]]
    width = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}[a["type"]]
    size = np.dtype(dtype).itemsize * width
    if v.get("byteStride", size) != size:
        raise ValueError("interleaved attributes")
    return np.frombuffer(data, dtype, a["count"] * width, v.get("byteOffset", 0) + a.get("byteOffset", 0)).reshape(-1, width)


def scraps(js: dict, data: bytes, size: tuple[int, int]) -> np.ndarray:
    """Which scrap of an atlas `size` (wide, high) each texel belongs to, 0 for none."""
    p = js["meshes"][0]["primitives"][0]
    uv = attribute(js, data, p["attributes"]["TEXCOORD_0"]).astype(float)
    f = attribute(js, data, p["indices"]).reshape(-1, 3).astype(int)
    same = np.unique((uv * 65536).round(), axis=0, return_inverse=True)[1].reshape(-1)     # the mesh splits more vertices than the atlas does
    f_uv, f = f, same[f]
    n = same.max() + 1
    e = np.concatenate([f[:, :2], f[:, 1:]])
    label = connected_components(coo_matrix((np.ones(len(e)), (e[:, 0], e[:, 1])), (n, n)), directed=False)[1]
    im = Image.new("I", size, 0)
    d = ImageDraw.Draw(im)
    for t, k in zip(uv[f_uv] * np.array(size), label[f[:, 0]]):
        d.polygon([tuple(q) for q in t], fill=int(k) + 1, outline=int(k) + 1)
    return np.asarray(im).astype(np.int64)


def bake(js: dict, data: bytes, base: Image.Image, normal: Image.Image | None, out: Path, size: int) -> None:
    n = size
    lin = np.asarray(base.convert("RGB").resize((n, n), Image.BOX), np.float32) / 255
    y = np.where(lin <= .04045, lin / 12.92, ((lin + .055) / 1.055) ** 2.4) @ np.array([.2126, .7152, .0722], np.float32)
    sheet = scraps(js, data, (n, n))
    layer = np.where(sheet > 0, sheet * 2654435761 % 4294967296 % CLASSES, -1)
    s = 7 * n / 1024
    around = np.ones_like(y)
    for k in range(CLASSES):
        m = (layer == k).astype(np.float32)
        a = gaussian_filter(y * m, s) / np.maximum(gaussian_filter(m, s), 1e-3)
        around = np.where(layer == k, a, around)
    detail = np.clip(y / np.maximum(around, .004), .3, 1.9)
    nm = np.zeros((n, n, 2), np.float32)
    if normal is not None:
        nm = np.asarray(normal.convert("RGB").resize((n, n), Image.BOX), np.float32)[..., :2] / 127.5 - 1
    whole = (sheet > 0) & (sheet == np.roll(sheet, 1, 0)) & (sheet == np.roll(sheet, 1, 1)) & (sheet == np.roll(sheet, -1, 0)) & (sheet == np.roll(sheet, -1, 1))
    k = np.clip(distance_transform_edt(whole) / 2, 0, 1).astype(np.float32)           # the last texels of a scrap hold its neighbour's or the scan's gap
    detail, nm = 1 + (detail - 1) * k, nm * k[..., None]
    rgb = np.dstack([nm * .5 + .5, detail * .5])
    write(Image.fromarray((np.clip(rgb, 0, 1) * 255).round().astype("u1")), out)


def pad(js: dict, data: bytes, im: Image.Image, size: int) -> Image.Image:
    """A sheet, `size` at its longest, with its gaps filled from the nearest scrap. Scans come with speckle there, which a texture's smaller copies
    mix into the animal's side."""
    a = np.asarray(im.convert("RGB"), np.float32)
    k = min(1, size / max(im.size))                                # not every sheet is square
    to = (round(im.width * k), round(im.height * k))
    inside = (scraps(js, data, im.size) > 0).astype(np.float32)
    small = lambda x: np.asarray(Image.fromarray(x).resize(to, Image.BOX))
    w = small(inside)
    out = np.dstack([small(a[..., c] * inside) for c in range(3)]) / np.maximum(w, 1e-3)[..., None]
    at = distance_transform_edt(w < 0.3, return_distances=False, return_indices=True)
    return Image.fromarray(np.clip(out[tuple(at)], 0, 255).round().astype("u1"))
