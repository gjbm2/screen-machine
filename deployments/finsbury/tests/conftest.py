"""finsbury's own tests: its live schedules, run with the generic test kit (tests/unit: scheduler_sim, ring_kit)."""

import sys as _sys
from pathlib import Path as _Path

_sys.path.insert(0, str(_Path(__file__).resolve().parents[3]))
from smconfig import isolate as _isolate  # noqa: E402  cut off from the house, first (smconfig/isolate.py)

_isolate.isolate()

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "tests" / "unit"))
