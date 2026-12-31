"""Several stills of the tank shell in one turn of the Unreal queue: the common driver (scene_still.py), called once for each. Never run outside the queue.

    PY="$HOME/.venvs/sm-aquarium/bin/python -m aquarium.tools.unreal_jobs"
    $PY add tank-shell --minutes 5 --who "Aquarium scenes" "tank_shell_still --tag r3 bar-south air-south"
    ... "tank_shell_still --tag r3 --materials solid,mirror bar-south spots-north=960x540x60"         # =WxHxFRAMES: a clip instead
    ... "tank_shell_still --tag t1 --cost bar-south=2560x1440x120 bar-south@tank-shell-dressed-s16=2560x1440x120"    # the engine's profile of each clip (cost.csv)
    ... "tank_shell_still --tag r7 --exr bar-south"                                                      # also a scene-linear EXR of it, for the HDR figure
    ... "tank_shell_still --tag r7 bar-south~0"                                                          # ~E: the post's exposure bias E (else the tanks' own, aq_tank_shell.EXPOSURE)

A picture is setting-TV[@RECORD][~EXPOSURE][=WxH[xFRAMES]]: bar (a long even lamp), spots (small lamps that make a net of light) or air (the terrarium), with south or north; @RECORD
draws it from another of the shell's records (tank_shell_export --steps 16 --dress writes tank-shell-dressed-s16). It is written to
<workspace>/renders/unreal/tank_shell_<tag>_<setting>_<tv>[_<record's last part>][_e<EXPOSURE>][_clip][_exr]/. The records must be fresh: tank_shell_export --dress, --dress --swap,
--which terrarium --dress.
"""
from __future__ import annotations

import argparse

from aquarium.tools import scene_still

# setting, TV -> the record that has it behind that TV
RECORDS = {("bar", "south"): "tank-shell-dressed", ("spots", "north"): "tank-shell-dressed", ("bar", "north"): "tank-shell-swapped-dressed",
           ("spots", "south"): "tank-shell-swapped-dressed", ("air", "south"): "tank-shell-terrarium-dressed", ("air", "north"): "tank-shell-terrarium-dressed"}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("pictures", nargs="*", metavar="SETTING-TV[@RECORD][~EXPOSURE][=WxH[xFRAMES]]")
    ap.add_argument("--tag", required=True)
    ap.add_argument("--plain", action="append", default=[], metavar="SETTING-TV[=WxHxFRAMES]", help="one more with the engine's own way of mixing frames, to lay beside (aq_tank_shell.WATER_MOVES)")
    ap.add_argument("--exr", action="append", default=[], metavar="SETTING-TV[@RECORD][~EXPOSURE][=WxH]", help="one more as a scene-linear EXR (no tone curve)")
    ap.add_argument("--cost", action="store_true", help="the engine's own profile of each clip, fetched to its folder as cost.csv")
    ap.add_argument("--materials", default="", help="build these first")
    a = ap.parse_args()
    ask = []
    for kind, given in (("", a.pictures), ("plain", a.plain), ("exr", a.exr)):
        for p in given:
            what, _, size = p.partition("=")
            what, _, ex = what.partition("~")
            what, _, rec = what.partition("@")
            n = [int(v) for v in (size or "1280x720").split("x")] + [1]
            ask.append((what, rec or RECORDS[tuple(what.split("-"))], bool(rec), n[0], n[1], n[2], kind, float(ex) if ex else None))
    base = ["--module", "aq_tank_shell", "--shaders", "tank_shell*.hlsl"]
    if a.materials:
        scene_still.main([*base, "--name", "tank_shell_materials", "--steps", "materials", "--call", f"materials=materials({a.materials.split(',')!r})"])
    for what, rec, own, w, h, frames, kind, ex in ask:
        name = (f"tank_shell_{a.tag}_{what.replace('-', '_')}" + ("_" + rec.rsplit("-", 1)[-1] if own else "") + ("" if ex is None else f"_e{ex:g}".replace("-", "m").replace(".", "p"))
                + ("_clip" if frames > 1 else "") + (f"_{kind}" if kind else ""))
        cost = a.cost and frames > 1
        more = (", cvars={'r.TSR.Resurrection': 1, 'r.TSR.ShadingRejection.Mode': 1}" if kind == "plain" else "") + (", exr=True" if kind == "exr" else "") + (", cost=True" if cost else "")
        scene_still.main([*base, "--name", name, "--size", f"{w}x{h}", "--steps", "level,still", *(["--cost"] if cost else []),
                          "--call", f"level=level('{what.split('-')[1]}-screen', '{rec}'" + ("" if ex is None else f", {ex!r}") + ")", "--call", f"still=still({{out}}, {{w}}, {{h}}, frames={frames}{more})"])


if __name__ == "__main__":
    main()
