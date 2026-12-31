"""pytest -p newreef: the tests' real reef is the copy of scene_next"""
import sys
from pathlib import Path
def pytest_collection_modifyitems(items):
    for m in {i.module for i in items}:
        if hasattr(m,"real_reef"): m.real_reef=lambda: Path("/tmp/claude-1000/s/275215689325/scratchpad/sw/reefn")
