"""open_ocean_engine with the world copied here (its builder's file is half edited)."""
import importlib.util, sys
O = "/tmp/claude-1000/s/881950641706/scratchpad/ocean-engine/pinned/"
import aquarium.service.world as W
for n in ("open_ocean_school", "open_ocean"):
    spec = importlib.util.spec_from_file_location("aquarium.service.world." + n, O + n + ".py")
    m = importlib.util.module_from_spec(spec); sys.modules[spec.name] = m; setattr(W, n, m); spec.loader.exec_module(m)
from aquarium.tools import open_ocean_engine as E
if __name__ == "__main__":
    E.main()
