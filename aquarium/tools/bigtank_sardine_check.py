"""The sardine's checks: the fusilier's (bigtank_fusilier_check.py), on its body.

    aquarium/tools/bigtank_cpu.sh python -m aquarium.tools.bigtank_sardine_check [wave] [move] [compile] [seam]
"""
import sys

from aquarium.tools import bigtank_export_sardine as E
from aquarium.tools import bigtank_fusilier_check as C

C.F, C.X = E.S, E.X

if __name__ == "__main__":
    sys.exit(C.main(sys.argv[1:]))
