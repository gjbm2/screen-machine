"""bigtank_shark_check on the side folder's exports: sidecheck.py move|seam"""
import sys, pathlib
from aquarium.tools import bigtank_export as X
X.OUT = pathlib.Path('/tmp/claude-1000/s/509632751876/scratchpad/side')
from aquarium.tools import bigtank_shark_check as C
assert 'scratchpad/ov' in C.__file__
sys.exit(0 if getattr(C, sys.argv[1])() else 1)
