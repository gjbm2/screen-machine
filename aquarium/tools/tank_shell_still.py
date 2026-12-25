"""Several stills of the tank shell in one turn of the Unreal queue: the common driver (scene_still.py), called once for each. Never run outside the queue.

    PY="$HOME/.venvs/sm-aquarium/bin/python -m aquarium.tools.unreal_jobs"
    $PY add tank-shell --minutes 5 --who "Aquarium scenes" "tank_shell_still --tag r3 bar-south air-south"
    ... "tank_shell_still --tag r3 --materials solid,mirror bar-south spots-north=960x540x60"         # =WxHxFRAMES: a clip instead

A picture is setting-TV: bar (a long even lamp), spots (small lamps that make a net of light) or air (the terrarium), with south or north. It is written to
<workspace>/renders/unreal/tank_shell_<tag>_<setting>_<tv>/. The records must be fresh: tank_shell_export --dress, --dress --swap, --which terrarium --dress.
"""
from __future__ import annotations

import argparse

from aquarium.tools import scene_still

# setting, TV -> the record that has it behind that TV
RECORDS = {("bar", "south"): "tank-shell-dressed", ("spots", "north"): "tank-shell-dressed", ("bar", "north"): "tank-shell-swapped-dressed",
           ("spots", "south"): "tank-shell-swapped-dressed", ("air", "south"): "tank-shell-terrarium-dressed", ("air", "north"): "tank-shell-terrarium-dressed"}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("pictures", nargs="+", metavar="SETTING-TV[=WxH[xFRAMES]]")
    ap.add_argument("--tag", required=True)
    ap.add_argument("--plain", action="append", default=[], metavar="SETTING-TV[=WxHxFRAMES]", help="one more with the engine's own way of mixing frames, to lay beside (aq_tank_shell.WATER_MOVES)")
    ap.add_argument("--materials", default="", help="build these first")
    a = ap.parse_args()
    ask = []
    for p in a.pictures + a.plain:
        what, _, size = p.partition("=")
        n = [int(v) for v in (size or "1280x720").split("x")] + [1]
        ask.append((what, RECORDS[tuple(what.split("-"))], n[0], n[1], n[2], len(ask) >= len(a.pictures)))
    base = ["--module", "aq_tank_shell", "--shaders", "tank_shell*.hlsl"]
    if a.materials:
        scene_still.main([*base, "--name", "tank_shell_materials", "--steps", "materials", "--call", f"materials=materials({a.materials.split(',')!r})"])
    for what, rec, w, h, frames, plain in ask:
        scene_still.main([*base, "--name", f"tank_shell_{a.tag}_{what.replace('-', '_')}" + ("_clip" if frames > 1 else "") + ("_plain" if plain else ""), "--size", f"{w}x{h}", "--steps", "level,still",
                          "--call", f"level=level('{what.split('-')[1]}-screen', '{rec}')", "--call", f"still=still({{out}}, {{w}}, {{h}}, frames={frames}" + (", cvars={'r.TSR.Resurrection': 1, 'r.TSR.ShadingRejection.Mode': 1}" if plain else "") + ")"])


if __name__ == "__main__":
    main()
