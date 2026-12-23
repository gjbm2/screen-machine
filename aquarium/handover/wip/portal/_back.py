"""What the checks share: the repo on the path, and the pictures they put behind the window.

    PORTAL_NOON   a bright 3840x2160 (or any 16:9) still of the reef; dusk and side light are made from it
    PORTAL_REEF   another, busier at the edges; PORTAL_NOON when unset
    PORTAL_FIRST  a third, optional
Any still from `python -m aquarium.tools.unreal_server render` does.
"""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("SM_DEPLOYMENT", "laptop")
NOON = os.environ.get("PORTAL_NOON")
REEF = os.environ.get("PORTAL_REEF") or NOON
FIRST = os.environ.get("PORTAL_FIRST")
if not NOON:
    sys.exit("set PORTAL_NOON to a 4K still of the reef (see _back.py)")
