"""The log fire's photographed surfaces: each one the scene names is there, whole, and described."""
import ast
import json
from pathlib import Path

import numpy as np
from PIL import Image

SRC = Path(__file__).resolve().parents[1] / "plugins" / "sources"
SCANS = SRC / "log_fire_scans"


def _use():
    for n in ast.parse((SRC / "log_fire.py").read_text()).body:
        if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") == "SCAN_USE":
            return ast.literal_eval(n.value)
    raise AssertionError("log_fire.py has no SCAN_USE")


def test_every_scan_is_there_and_whole():
    meta, use = json.loads((SCANS / "scans.json").read_text()), _use()
    assert len(use) <= 16                                     # (the kernels' table)
    for key, tint, _turn, big in use:
        assert len(tint) == 3 and big > 0
        assert meta[key]["size"] > 0 and meta[key]["relief"] >= 0 and "(CC0)" in meta[key]["of"]
        with Image.open(SCANS / f"{key}.webp") as c, Image.open(SCANS / f"{key}_n.webp") as n:
            assert c.size == (2048, 2048) and n.size == (2048, 4 * 2048)      # (the kernels' size of them)


def test_a_scan_joins_up_with_itself():
    for key, *_ in _use():
        a = np.asarray(Image.open(SCANS / f"{key}.webp").convert("L"), np.float32)
        seam = np.abs(a[:, 0] - a[:, -1]).mean() / max(np.abs(np.diff(a, axis=1)).mean(), 1.0)
        assert seam < 3.0, (key, seam)
