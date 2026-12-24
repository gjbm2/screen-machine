"""The big tank's world from the scratch scene, for the runner's own loop: scratch_world:World"""
from pathlib import Path
from aquarium.service.world import bigtank as B
SC = Path("/tmp/claude-1000/s/509632751876/scratchpad/turtle/scene/big-tank.json")
class World(B.World):
    def __init__(self, *a, **k):
        k.setdefault("propel", "shark")
        super().__init__(*a, **k)
        import sys
        print("scratch world: propel", self.tank.get("propel"), [type(x).__module__.split(".")[-1] for x in self.waters], file=sys.stderr, flush=True)
