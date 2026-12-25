"""The open ocean's world recorded at 60 pictures a second, for the HDR clip: open_ocean_engine.tape's own code, but into a folder of its own
(<workspace>/assets/open-ocean-hdr/), so that the scene builders' recording, spec and moments stay as they are. No Unreal, no graphics card.

    aquarium/tools/builder_cpu.sh python aquarium/handover/wip/hdr/record.py --at 126 --seconds 14 --seed 1
"""
import argparse
import json

from aquarium.tools import open_ocean_engine as E
from aquarium.tools.common import win
from aquarium.tools.unreal_run import stamp

ap = argparse.ArgumentParser()
ap.add_argument("--at", type=float, default=126)
ap.add_argument("--seconds", type=float, default=14)
ap.add_argument("--seed", type=int, default=1)
a = ap.parse_args()

out = E.OUT.parent / "open-ocean-hdr"
out.mkdir(exist_ok=True)


def spec(poses=None, tape=None):
    f = out / "tape.exr"
    (out / "tape.json").write_text(json.dumps({"tape": tape, "texture": {"file": win(f), "from": f.name, "kind": "hdr", "stamp": stamp(f), "address": "clamp"}}))


E.OUT, E.RATE, E.spec = out, 60, spec
E.tape(a.at, a.seconds, a.seed)
(out / "view.json").write_text(json.dumps(E.G.view_doc(E.VIEW)))
print("written", out)
