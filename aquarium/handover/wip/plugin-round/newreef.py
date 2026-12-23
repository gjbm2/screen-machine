"""pytest -p newreef: the tests' real reef is the copy of scene_next; SWELL=1.6 makes every world's water that lively"""
import os
from pathlib import Path
def pytest_collection_modifyitems(items):
    for m in {i.module for i in items}:
        if hasattr(m,"real_reef"): m.real_reef=lambda: Path("/tmp/claude-1000/s/275215689325/scratchpad/plugin2/scene_new")
S=float(os.environ.get("SWELL","1"))
if S!=1:
    from aquarium.service.world.water import Water
    was=Water.__init__
    def init(self,rng):
        was(self,rng); self.swell=S; self.move(0.0,0.0)
    Water.__init__=init
