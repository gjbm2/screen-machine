"""Every test run is a deployment's run: the tests read the shipped finsbury deployment (deployments/finsbury) unless
SM_DEPLOYMENT says otherwise. smconfig refuses to guess, so without this an unselected test run would stop at import."""

import sys as _sys
from pathlib import Path as _Path

_sys.path.insert(0, str(_Path(__file__).resolve().parents[0]))
from smconfig import isolate as _isolate  # noqa: E402  cut off from the house, first (smconfig/isolate.py)

_isolate.isolate()

import os

os.environ.setdefault("SM_DEPLOYMENT", "finsbury")

# not tests, whatever their names: two of the app's pages, a script that writes on a real screen, two that work a GPU
collect_ignore = ["routes/test_buckets_ui.py", "routes/test_scheduler_ui.py", "utils/test_ws.py",
                  "stream_service/tools/fire/switch_test.py", "tools/gpu_watch/heat_test.py"]
