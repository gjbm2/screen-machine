"""aquarium/tools/look_contrast.py gives the big tank study's numbers (aquarium/handover/big-tank-rendering.md, section 1). No Unreal, no card, nothing of the house."""
import numpy as np
import pytest
from PIL import Image

from aquarium.tools import look_contrast as LC


def synthetic() -> np.ndarray:
    """Two waters, a warm thing, bright specks, a little noise: 320 x 180."""
    rng = np.random.default_rng(7)
    a = np.zeros((180, 320, 3), np.uint8)
    a[:] = (10, 60, 120)
    a[:, 160:] = (40, 140, 200)
    a[60:120, 40:120] = (120, 110, 90)
    a[::8, ::8] = (230, 240, 245)
    return np.clip(a.astype(int) + rng.integers(-6, 7, (180, 320, 1)), 0, 255).astype(np.uint8)


def test_the_study_script_numbers(tmp_path):
    """Figures of the study's own script (render/tools/measure.py of 24 Dec) on this same picture, 25 Dec."""
    p = tmp_path / "s.png"
    Image.fromarray(synthetic()).save(p)
    m = LC.measure(str(p))
    assert m["range_1_99"] == pytest.approx(4.452374286539334, abs=1e-9)
    assert m["range_5_95"] == pytest.approx(2.6768991549632695, abs=1e-9)
    assert m["local_rms"] == pytest.approx(0.5445517310097918, abs=1e-9)
    assert m["p1"] == pytest.approx(0.03879050496737235, abs=1e-12)
    assert m["p99"] == pytest.approx(0.8492267103318837, abs=1e-12)
    assert m["middle_srgb"] == [40, 134, 194]
    assert m["blue_over_green"] == pytest.approx(2.2629403495394906, abs=1e-9)
    assert m["radius_px"] == 16.0


def test_by_hand():
    """Two flat halves: the range is the ratio of their luminances, and a flat picture has no local contrast and no red."""
    a = np.zeros((100, 400, 3), np.uint8)
    a[:, :200], a[:, 200:] = 40, 160
    m = LC.measure_array(a)
    assert m["range_1_99"] == pytest.approx(np.log2(LC.linear(np.float64(160)) / LC.linear(np.float64(40))), abs=1e-9)   # 3.53 stops
    flat = LC.measure_array(np.full((90, 160, 3), (12, 141, 185), np.uint8))
    assert flat["range_1_99"] == 0 and flat["local_rms"] == 0 and flat["warm_share"] == 0
    assert not LC.check(flat)["range_1_99"] and not LC.check(flat)["local_rms"] and not LC.check(flat)["p1"]


def test_crop_in_pixels_and_fractions(tmp_path):
    p = tmp_path / "s.png"
    Image.fromarray(synthetic()).save(p)
    px, fr = LC.measure(str(p), ["0", "0", "160", "90"]), LC.measure(str(p), ["0", "0", "0.5", "0.5"])
    assert px["size"] == fr["size"] == [160, 90] and px["local_rms"] == fr["local_rms"]
    assert LC.parse("a b.jpg::0,0,1600,560") == ("a b.jpg", ["0", "0", "1600", "560"])
