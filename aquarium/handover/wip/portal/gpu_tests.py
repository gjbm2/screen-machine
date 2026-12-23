"""The tests that need the GPU: pytest lives in .venv and CuPy in the stream venv, so this borrows the one for the other.

    flock /tmp/aquarium-gpu.lock env SM_GPU_TESTS=1 SM_TEST_GPU=0 SM_DEPLOYMENT=<id> \
        ~/.venvs/sm-stream/bin/python aquarium/handover/wip/portal/gpu_tests.py -q stream_service/tests/test_portal.py
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT))
sys.path.append(str(next((ROOT / ".venv/lib").glob("python3*/site-packages"))))
import pytest  # noqa: E402

sys.exit(pytest.main(sys.argv[1:]))
