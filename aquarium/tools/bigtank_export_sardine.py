"""The big tank's sardine for Unreal: bigtank_export_fusilier.py run on the sardine's body and skin. Writes SM_BigTankSardine.glb, its three
sheets and bigtank_sardine.json into <workspace>/assets/big-tank/. One look, so one mesh; the material is the fusilier's build
(aq_bigtank.fusilier) with the numbers in LOOK below.

    aquarium/tools/bigtank_cpu.sh python -m aquarium.tools.bigtank_export_sardine [mesh] [maps] [spec]
"""
from __future__ import annotations

import sys

from aquarium.tools import bigtank_export_fusilier as X
from aquarium.tools import bigtank_sardine as S
from aquarium.tools import bigtank_sardine_skin as K

X.S, X.K, X.KIND, X.SHEET, X.NAME, X.LOOKS = S, K, "sardine", {"sardine": 1024}, {"sardine": "Sardine"}, {}      # 1024, as the fusilier: at 512 the back's edge was in steps at a metre
X.ROWS, X.LENGTHS, X.GROUP = 34, (.11, .15), 60
# (each number: X.spec). A fusilier is paint with some mirror; a sardine is a mirror. In the water it is the water's own colour with one white streak
# along its upper flank (iNaturalist 123396879): so the lit water comes in only where the flank turns well up,
# just under the dark of the back, and moves up and down the side as the fish rolls
X.LOOK = {"skin": (1.0, 0.20, 0.40, 1.0), "wet": (0.06, 0.50, 0.28, 0.80), "sheen": (0.95, 0.18, 6.0, 0.75), "fin": (0.40, 0.80, 0.9, 0.0)}

if __name__ == "__main__":
    X.run(sys.argv[1:])
