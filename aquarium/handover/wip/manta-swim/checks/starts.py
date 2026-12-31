"""starts.py seed propel : where the mantas start, and their heading, in a fresh world"""
import sys, os, numpy as np
from pathlib import Path
from aquarium.service.world import bigtank as B
from aquarium.service.tests.test_bigtank import VIEWS
w = B.World(None, int(sys.argv[1]), VIEWS, scene=Path("aquarium/scene/big-tank.json"), propel=sys.argv[2])
for a in w.animals:
    if "manta" in type(a).__name__.lower(): print(type(a).__name__, np.round(a.pos, 2), round(float(np.degrees(a.yaw))), round(float(a.speed), 2))
