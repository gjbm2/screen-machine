"""finsbury's own tests: its live schedules, run with the generic test kit (tests/unit: scheduler_sim, ring_kit)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "tests" / "unit"))
