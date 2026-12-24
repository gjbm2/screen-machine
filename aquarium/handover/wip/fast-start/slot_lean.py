"""What the published slot's engine leaves out, so that it starts sooner (aquarium/handover/wip/fast-start/RESUME.md).

The slot only draws. It needs our own plug-in and nothing of the 317 that the editor turns on by itself, and none of the editor's translated
names. The projects that the tools build and import in need those, so this is written into a slot after its copy is made, never into git's project.
``apply`` may run any number of times on one slot: the live slot's Config is the next one's start.
"""
from __future__ import annotations

import json
from pathlib import Path

PLUGINS = ("SMAquarium",)               # a scene whose content needs an engine plug-in (Niagara, say) names it here
MARK = "; --- the slot's own, written by aquarium/tools/slot_lean.py: everything below"
INI = {
    # the project's names EnhancedInput's classes; without that plug-in the engine stops 5 s to report them
    "DefaultInput.ini": ("[/Script/Engine.InputSettings]", "DefaultPlayerInputClass=/Script/Engine.PlayerInput",
                         "DefaultInputComponentClass=/Script/Engine.InputComponent"),
    # 39 MB of the editor's menus, tool tips and property names: 1 s. The engine's own text stays
    "DefaultEditor.ini": ("[Internationalization]", "!LocalizationPaths=ClearArray", "!ToolTipLocalizationPaths=ClearArray",
                          "!PropertyNameLocalizationPaths=ClearArray"),
}


def apply(slot: Path) -> None:
    project = slot / "Aquarium.uproject"
    d = json.loads(project.read_text())
    d["DisableEnginePluginsByDefault"] = True
    d["Plugins"] = [{"Name": n, "Enabled": True} for n in PLUGINS]
    project.write_text(json.dumps(d, indent="\t") + "\n")
    for name, lines in INI.items():
        p = slot / "Config" / name
        before = p.read_text(encoding="utf-8-sig").split(MARK)[0].rstrip() if p.exists() else ""
        p.write_text(before + "\n\n" * bool(before) + MARK + "\n" + "\n".join(lines) + "\n")
