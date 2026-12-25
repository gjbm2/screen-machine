"""The open ocean as its two screens see it from two sides: stills for judging, in a level of their own (OpenOcean/Trial/Angles). Nothing that is live is written.

    level(screen, moment)      both named in <workspace>/assets/open-ocean/angles.json: {"cameras": {screen: ...}, "poses": {moment: [{"mesh", "row"}]}}
    still(out, w, h)           as live: every point drawn, the plain smoother

    scene_still --module aq_open_ocean_angles --view open-ocean --steps level,still --name angles_left --size 2560x1440 --call "level=level('south-screen', 'm')"
"""
import json
import os

import aq_open_ocean as O
from aq_lib import WORK

AT = O.S.folder + "/Trial/Angles/" + O.S.name


def _file():
    with open(os.path.join(WORK, "..", "assets", "open-ocean", "angles.json"), encoding="utf-8") as f:
        return json.load(f)


def level(screen="south-screen", moment="m"):
    d, S = _file(), O.S
    rows = {}
    for a in d["poses"].get(moment, []):
        rows.setdefault(a["mesh"], []).append(a["row"])
    S.map, O._with["tape"] = AT, False
    S.camera, S._posed = (lambda name: d["cameras"][name]), (lambda name: list(rows.items()))
    O._level(screen, "none")


def still(out_dir, width=2560, height=1440, percent=100, cvars=None):
    O._render(out_dir, width, height, 1, 60, percent, {**O.W.cvars, "r.AntiAliasingMethod": 1, **(cvars or {})}, at=AT, SEQ="Seq_Angles")


leave = O.leave
