"""The portal window's edge: its layers read, checked and fitted to other sizes, and what happens without them.

The drawing itself is tested on a GPU, opt-in (SM_GPU_TESTS=1 [SM_TEST_GPU=0]), with small made-up layers."""
from __future__ import annotations

import json
import logging

import numpy as np
import pytest

from stream_service.plugins._lib import portal

from .conftest import GPU

W, H, GRID, SCALE = 384, 216, (6, 4), 1e-5


def layers(folder, **meta):
    """A frame 6 px wide whose metal answers to the left or right half of the sea, then 4 px of glass that looks 20 px
    further in and lets half through."""
    y, x = np.mgrid[0:H, 0:W]
    depth = np.minimum(np.minimum(x, W - 1 - x), np.minimum(y, H - 1 - y))
    idx = np.flatnonzero(depth < 10)
    metal, left = depth.flat[idx] < 6, x.flat[idx] < W // 2
    base = np.zeros((len(idx), 25), np.uint16)
    column = np.arange(24) % GRID[0]
    base[:, :24] = np.where(metal[:, None] & ((column < 3)[None] == left[:, None]), 1000, 0)
    base[:, 24] = np.where(metal, 1000, 0)
    glass = np.zeros((len(idx), 5), np.float32)
    glass[~metal, 0] = 0.5
    glass[~metal, 1] = np.where(left[~metal], 20, -20)
    np.savez(folder / portal.FILE, idx=idx.astype(np.uint32), base=base, glass=glass,
             meta=np.array(json.dumps({"format": portal.FORMAT, "w": W, "h": H, "grid": GRID, "scale": SCALE, **meta})))
    return folder


def said(caplog) -> list:
    return [r.getMessage() for r in caplog.records if r.name == portal.log.name]


@pytest.mark.parametrize("what", ["none", "empty", "rubbish", "old", "shape"])
def test_without_usable_layers_it_says_so_once_and_does_nothing(tmp_path, caplog, what):
    size = (W, H)
    if what == "rubbish":
        (tmp_path / portal.FILE).write_bytes(b"not a zip")
    elif what == "old":
        layers(tmp_path, format=portal.FORMAT - 1)
    elif what == "shape":
        layers(tmp_path)
        size = (H, W)
    frame = np.full((size[1], size[0], 4), 90, np.uint8)
    with caplog.at_level(logging.INFO):
        p = portal.Portal(None, None if what == "none" else tmp_path, *size, 0)
        for _ in range(3):
            p.apply(frame, 1 / 60)
        p.close()
        p.apply(frame, 1 / 60)
    assert len(said(caplog)) == 1 and p.bytes == 0
    assert (frame == 90).all()


@pytest.mark.parametrize("size", [(192, 108), (256, 144), (576, 324), (300, 169)])
def test_another_size_keeps_the_light_and_the_glass(tmp_path, size):
    la = portal.load(layers(tmp_path))
    out = portal.fit(la, *size)
    assert (np.diff(out["idx"].astype(np.int64)) > 0).all() and out["idx"].max() < size[0] * size[1]
    # the share of the light that the whole frame gives back
    share = lambda a: a["base"].astype(float).sum(0) / (a["w"] * a["h"])
    assert np.allclose(share(out), share(la), rtol=0.02)
    # and of the picture that it takes away
    lost = lambda a: (1 - a["glass"][:, 0] - a["glass"][:, 4]).sum() / (a["w"] * a["h"])
    assert lost(out) == pytest.approx(lost(la), rel=0.02)
    bent = out["glass"][out["glass"][:, 0] > 0.3]
    assert np.allclose(np.abs(bent[:, 1]), 20 * size[0] / W, rtol=0.35)


# -- on a GPU --------------------------------------------------------------------------------------------------------

@pytest.fixture
def cp():
    import cupy
    with cupy.cuda.Device(GPU):
        yield cupy


def picture(cp, left, right):
    a = cp.full((H, W, 4), 255, cp.uint8)
    a[:, : W // 2, :3], a[:, W // 2 :, :3] = cp.asarray(left, cp.uint8), cp.asarray(right, cp.uint8)
    return a


@pytest.mark.gpu
def test_the_metal_answers_to_the_picture_and_the_middle_is_untouched(cp, tmp_path):
    p = portal.Portal(cp, layers(tmp_path), W, H, GPU)
    a = picture(cp, (0, 0, 200), (200, 0, 0))
    was = a.copy()
    p.apply(a, 1 / 60)
    assert (a[10:-10, 10:-10] == was[10:-10, 10:-10]).all() and (a[..., 3] == 255).all()
    l, r = cp.asnumpy(a[60:150, :6, :3]).mean((0, 1)), cp.asnumpy(a[60:150, -6:, :3]).mean((0, 1))
    assert l[2] > 2 * l[0] and r[0] > 2 * r[2]
    glass = cp.asnumpy(a[60:150, 6:10, 2]).astype(float)                    # half the light of the picture beside it
    assert abs(glass.mean() - 255 * (1.055 * (0.5 * ((200 / 255 + 0.055) / 1.055) ** 2.4) ** (1 / 2.4) - 0.055)) < 1.5


@pytest.mark.gpu
def test_the_light_eases_after_the_picture_and_strength_scales(cp, tmp_path):
    p = portal.Portal(cp, layers(tmp_path), W, H, GPU)
    level = lambda a: float(a[60:150, :6, 1].mean())

    def draw(v, strength=1.0):
        a = picture(cp, (v,) * 3, (v,) * 3)
        p.strength = strength
        p.apply(a, 1 / 60)
        return level(a)
    dark = draw(20)
    seen = [draw(220) for _ in range(60)]
    assert dark < seen[0] < 0.75 * seen[-1] and all(b >= a - 0.6 for a, b in zip(seen, seen[1:]))
    assert abs(draw(220, 0.5) - (220 + seen[-1]) / 2) < 1.5
    assert draw(220, 0.0) == 220 and draw(220, float("nan")) == 220
    assert abs(draw(20) - dark) < 1.0                                       # back from nothing: lit by the picture of now


@pytest.mark.gpu
def test_a_dark_sea_leaves_the_metal_lit_warm_by_the_room(cp, tmp_path):
    p = portal.Portal(cp, layers(tmp_path), W, H, GPU)
    a = picture(cp, (0, 0, 0), (0, 0, 0))
    p.apply(a, 1 / 60)
    r, g, b = cp.asnumpy(a[60:150, :6, :3]).mean((0, 1))
    assert r > g > b > 1


@pytest.mark.gpu
def test_the_room_goes_down_part_of_the_way_with_the_sea_and_slowly(cp, tmp_path):
    folder = layers(tmp_path)
    with np.load(folder / portal.FILE) as z:
        la = dict(z)
    la["base"][:, :24] = 0                                                  # metal that sees only the room
    np.savez(folder / portal.FILE, **la)
    p = portal.Portal(cp, folder, W, H, GPU)

    def draw(v, dt):
        a = picture(cp, (v,) * 3, (v,) * 3)
        p.apply(a, dt)
        return float(a[60:150, :6, 0].mean())
    day = draw(130, 1 / 60)
    assert day - draw(20, 1 / 60) < 1.0                                     # a cloud does not dim the lamp at once
    for _ in range(40):
        dusk = draw(20, 0.5)
    assert 0.4 * day < dusk < 0.8 * day


@pytest.mark.gpu
def test_the_glass_hardly_outshines_the_water_beside_it(cp, tmp_path):
    p = portal.Portal(cp, layers(tmp_path), W, H, GPU)
    a = picture(cp, (60,) * 3, (60,) * 3)
    a[60:150, 22:40, :3] = 255                                              # where the glass at the left edge looks
    p.apply(a, 1 / 60)
    assert 30 < float(a[80:130, 6:10, 1].mean()) < 100                      # uncapped: 188


@pytest.mark.gpu
def test_a_wrong_frame_is_left_alone(cp, tmp_path, caplog):
    p = portal.Portal(cp, layers(tmp_path), W, H, GPU)
    a = cp.full((H // 2, W, 4), 90, cp.uint8)
    p.apply(a, 1 / 60)
    p.apply(a, 1 / 60)
    assert (a == 90).all() and len(said(caplog)) == 1 and p.bytes == 0


def test_a_file_on_a_windows_drive_is_copied_once_and_again_when_it_changes(monkeypatch, tmp_path):
    layers(tmp_path)
    real, reads, here = portal.Path, [], tmp_path / portal.FILE

    class Windows(type(here)):
        """The same file, as if it lay under /mnt/."""
        def __str__(self):
            return "/mnt/c/portal.npz"

        def __fspath__(self):
            return self.as_posix()

        def as_posix(self):
            return here.as_posix()

        def stat(self, **k):
            return here.stat()

        def read_bytes(self):
            reads.append(1)
            return here.read_bytes()
    monkeypatch.setattr(portal, "KEPT", tmp_path / "kept")
    first = portal.near(Windows(here))
    assert first.parent == tmp_path / "kept" and first.read_bytes() == here.read_bytes() and portal.near(Windows(here)) == first and len(reads) == 1
    here.write_bytes(here.read_bytes() + b"x")
    again = portal.near(Windows(here))
    assert again != first and len(reads) == 2 and list((tmp_path / "kept").iterdir()) == [again]
    assert portal.near(here) == here and real is portal.Path
