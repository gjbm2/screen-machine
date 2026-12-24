"""pytest -p scratch_scene: the big tank's world and cast read the scratch copy of the scene (propel shark,turtle), not the live file."""
from pathlib import Path
from aquarium.service.world import bigtank as B
SC = Path("/tmp/claude-1000/s/509632751876/scratchpad/turtle/scene/big-tank.json")
live = B.SCENE
B.SCENE = SC
for f in (B.World.__init__, B.Cast.__init__):
    f.__defaults__ = tuple(SC if d is live else d for d in f.__defaults__)
assert SC in B.World.__init__.__defaults__ and SC in B.Cast.__init__.__defaults__
def pytest_report_header(config):
    import json
    return "big tank scene: %s (propel %s)" % (SC, json.loads(SC.read_text())["tank"].get("propel"))
