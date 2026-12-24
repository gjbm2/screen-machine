"""bigtank_export_shark into a side folder: side.py kind steps..."""
import sys, pathlib
from aquarium.tools import bigtank_export as X, bigtank_export_shark as E
X.OUT = pathlib.Path('/tmp/claude-1000/s/509632751876/scratchpad/side'); assert 'scratchpad/ov' in E.__file__, E.__file__
print('to', X.OUT, 'from', E.__file__, flush=True)
for q in sys.argv[2:]: getattr(E, q)(sys.argv[1])
