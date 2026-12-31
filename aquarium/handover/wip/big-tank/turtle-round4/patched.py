import sys, runpy
from pathlib import Path
import aquarium.tools.bigtank_turtle_check as C
C.MC.SHADERS=Path("/tmp/claude-1000/s/509632751876/scratchpad/turtle/shaders")
sys.argv=["bigtank_turtle_check","move"]; print(C.move())
print("done")
