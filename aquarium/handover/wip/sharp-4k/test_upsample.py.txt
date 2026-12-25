"""The one filter that brings every scene drawn below 4K up to it (plugins/_lib/upsample.py).  GPU: SM_GPU_TESTS=1."""
import numpy as np
import pytest

pytestmark = pytest.mark.gpu


def up(a: np.ndarray, W: int, H: int) -> np.ndarray:
    import cupy as cp
    from stream_service.gpu import raw_module
    from stream_service.plugins._lib import upsample as u
    out = cp.zeros((H, W, 4), cp.uint8)
    h, w = a.shape[:2]
    u.launch_2d(raw_module(u._SRC).get_function("upsample"), W, H, (cp.asarray(a), out, *(np.int32(v) for v in (w, h, W, H))))
    return cp.asnumpy(out)[..., :3].astype(int)


def test_flat_stays_flat_and_the_same_size_stays_the_same():
    assert (up(np.full((54, 96, 4), 137, np.uint8), 384, 216) == 137).all()
    a = np.random.default_rng(0).integers(0, 256, (54, 96, 4), dtype=np.uint8)
    assert (up(a, 96, 54) == a[..., :3]).all()


def test_an_edge_is_crisp_and_has_no_halo():
    a = np.zeros((40, 40, 4), np.uint8)
    a[:, 20:] = 200
    line = up(a, 80, 80)[40, :, 0]
    assert ((line > 5) & (line < 195)).sum() <= 2 and line.max() <= 224      # bilinear: a slope of 2 with grey on both sides


def test_a_slow_gradient_has_no_steps_back():
    a = np.repeat(np.linspace(40, 60, 96).round().astype(np.uint8)[None, :, None], 54, 0).repeat(4, 2)
    assert (np.diff(up(a, 192, 108)[50, :, 0]) >= 0).all()
