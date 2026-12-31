"""aquarium/tools/look_local.py: the engine's local exposure worked out offline. No Unreal, no card, nothing of the house."""
import numpy as np

from aquarium.tools import look_local as LL


def scene() -> np.ndarray:
    """Scene-linear, 256 x 384: flat water on the left, a textured rock on the right with a few bright specks on it."""
    rng = np.random.default_rng(3)
    a = np.empty((256, 384, 3))
    a[:] = (.02, .12, .22)
    a[:, 192:] = (.05, .06, .07) * (1 + .5 * rng.random((256, 192, 1)))
    a[::32, 192::32] = (1.5, 1.6, 1.7)
    return a


def test_the_curve_comes_back():
    s = LL.tone(scene())
    back = LL.tone(LL.untone(np.uint8(np.clip(s + .5, 0, 255))))
    assert np.abs(back - s).mean() < .6


def test_strength_one_changes_nothing():
    x = scene()
    assert np.allclose(LL.engine(x, 1.0), x)


def test_texture_lifted_flat_water_left():
    x = scene()
    y = LL.engine(x, 2.0)
    water = (slice(40, 200), slice(40, 150))
    assert np.abs(y[water] / x[water] - 1).max() < .02          # a flat field keeps its light (it shares a bin, 0.39 stops, with what is near it)
    rock = (slice(40, 200), slice(230, 340))
    spread = lambda v: np.std(np.log2(LL.lum(v[rock])))   # noqa: E731
    assert spread(y) > 1.3 * spread(x)
