"""pytest -p nextreef: 'the reef' of the tests is the new one (a copy of scene_next)."""
from pathlib import Path
from aquarium.service import config
from aquarium.tools import common
WS=Path("/tmp/claude-1000/s/275215689325/scratchpad/schools2/ws")
common.workspace=lambda: WS
config.built_scene=lambda: WS/"scene"
