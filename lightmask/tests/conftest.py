"""lightmask/pytest.ini anchors this suite here, so the repo root's conftest.py is not loaded: select the deployment the
same way (the shipped finsbury unless SM_DEPLOYMENT says otherwise). lightmask reads the deployment's intensity.json and
publish-destinations.json, and Flask's config.py (which it executes) reads the deployment too."""

import sys as _sys
from pathlib import Path as _Path

_sys.path.insert(0, str(_Path(__file__).resolve().parents[2]))
from smconfig import isolate as _isolate  # noqa: E402  cut off from the house, first (smconfig/isolate.py)

_isolate.isolate()

import os

os.environ.setdefault("SM_DEPLOYMENT", "finsbury")
