"""The service's flags (deployments/<id>/services/sm-aquarium.env, passed by scripts/ctl) and where the engine is."""
from __future__ import annotations

import argparse
import re
import runpy
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

import smconfig

from .views import SCALE
from .world import EVENTS
from .world.bigtank import EVENTS as BIGTANK_EVENTS
from .world.bigtank import eye as bigtank_eye

REPO = smconfig.REPO_ROOT
SCENE_DIR = REPO / "aquarium" / "scene"
PRIORITIES = ("BelowNormal", "Normal", "AboveNormal")


@dataclass(frozen=True)
class Exhibit:
    """One scene: what the engine opens, what lives in it and how it is looked at. One engine draws one at a time."""
    name: str
    map: str                                        # the engine's
    label: str = ""                                 # what a person calls it
    world: str = "aquarium.service.world.sim:World"         # "module:Class", run in a process of its own (world/runner.py)
    cast: str = "aquarium.service.world.cast:Cast"
    events: tuple[str, ...] = ()
    files: tuple[str, ...] = ()                     # what the world reads from the slot's scene/ (tools/publish.py takes them there)
    day: str | None = None                          # its hours and their light (aquarium/scene/); None: as the level was built
    scale: float = 1.0                              # room metres to world metres
    eye_back: float | None = None                   # room metres from the glass, and below the pane's middle; None: views.py's own
    eye_drop: float | None = None


EXHIBITS = {e.name: e for e in (
    Exhibit("reef", "/Game/Aquarium/Reef", "the coral reef", events=EVENTS, files=("reef.json", "reef_sdf.npz"), day="day.yaml", scale=SCALE),
    # a window into a room full of water: life size, the eye where a person stands (aquarium/handover/big-tank.md). Its world reads the repo's own scene file
    Exhibit("big-tank", "/Game/Aquarium/BigTank", "the big tank", world="aquarium.service.world.bigtank:World", cast="aquarium.service.world.bigtank:Cast",
            events=BIGTANK_EVENTS, scale=1.0, **dict(zip(("eye_back", "eye_drop"), bigtank_eye()))),
)}
DEFAULT = "reef"


def quality() -> dict[str, dict]:
    """name -> console variables: the same table that the clips and the bench are made with."""
    return runpy.run_path(str(REPO / "aquarium" / "unreal" / "Python" / "aq_quality.py"))["QUALITY"]


def parse(argv: list[str] | None = None) -> argparse.Namespace:
    ap = argparse.ArgumentParser(prog="python -m aquarium.service", description="The aquarium (docs/AQUARIUM.md)")
    ap.add_argument("--port", type=int, required=True)
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--link-port", type=int, default=None, help="default: the deployment's ports.aquarium_link")
    ap.add_argument("--link-host", default="127.0.0.1", help="where the link listens; Windows reaches WSL's loopback")
    ap.add_argument("--engine", choices=["unreal", "fake"], default="unreal", help="fake: aquarium/tools/fake_engine.py")
    ap.add_argument("--size", type=_size, default=(2560, 1440), help="render size of a view, WxH")
    ap.add_argument("--size-shared", type=_size, default=None, help="... of each view when several are open; default: the same")
    ap.add_argument("--fps", type=int, default=60)
    ap.add_argument("--resolution", type=float, default=0.5, help="render fraction the upscaler starts from")
    ap.add_argument("--quality", choices=list(quality()), default="laptop", help="which settings of unreal/Python/aq_quality.py")
    ap.add_argument("--bitrate-mbps", type=float, default=120.0)
    ap.add_argument("--idle-s", type=float, default=600.0, help="stop the engine this long after the last viewer")
    ap.add_argument("--priority", choices=PRIORITIES, default="BelowNormal", help="the engine's, on Windows' processor")
    ap.add_argument("--start-s", type=float, default=300.0, help="give up on a start after this long")
    ap.add_argument("--change-s", type=float, default=45.0, help="another scene: the running engine opens its map itself, and is stopped "
                    "and started instead if no picture has come after this long; 0: always stop and start")
    ap.add_argument("--eye-strength", type=float, default=0.5, help="0: each screen straight on; 1: the true shared eye")
    ap.add_argument("--cvar", action="append", default=[], metavar="NAME=VALUE", help="engine console variable, at start-up")
    ap.add_argument("--adapter", type=int, default=None, help="which graphics card draws (its number in Unreal's log, \"Found D3D12 adapter\"); "
                    "default: Unreal's own choice")
    ap.add_argument("--seed", type=int, default=1, help="the world's")
    ap.add_argument("--log-level", default="INFO")
    a = ap.parse_args(argv)
    if a.link_port is None:
        a.link_port = smconfig.port("aquarium_link")
    for c in a.cvar:
        if not re.fullmatch(r"[A-Za-z0-9_.]+=[A-Za-z0-9_.+-]+", c):
            ap.error(f"--cvar {c!r} is not NAME=VALUE")
    return a


def _size(s: str) -> tuple[int, int]:
    m = re.fullmatch(r"(\d{3,4})x(\d{3,4})", s)
    if not m or int(m[1]) % 2 or int(m[2]) % 2:
        raise argparse.ArgumentTypeError(f"{s!r} is not WxH in even numbers")
    return int(m[1]), int(m[2])


# ---------------------------------------------------------------- the engine

SLOTS = ("Live_a", "Live_b")                          # aquarium/tools/publish.py


def _project(ws: Path) -> Path:
    """The published slot, or the project that the tools build in when nothing has been published yet."""
    pointer = ws / "unreal" / "live.txt"
    name = pointer.read_text().strip() if pointer.exists() else ""
    return ws / "unreal" / (name if name in SLOTS else "Aquarium")


def _paths() -> tuple[Path, Path]:
    """(UnrealEditor-Cmd.exe, the project folder in the workspace). FileNotFoundError says what is not set."""
    dep = smconfig.deployment()
    root, ws = dep.host_path("unreal_engine"), dep.host_path("aquarium_workspace")
    if root is None or ws is None:
        raise FileNotFoundError(f"host.{'unreal_engine' if root is None else 'aquarium_workspace'} is not set in "
                                "deployment.yaml")
    return root / "Engine" / "Binaries" / "Win64" / "UnrealEditor-Cmd.exe", _project(ws)


def built_scene() -> Path:
    """Where the reef builder leaves the shape of the drawn rock (reef_sdf.npz, reef.json): outside git, with the assets.
    Without a workspace, the repo's folder, and the world falls back to its stand-in reef."""
    ws = smconfig.deployment().host_path("aquarium_workspace")
    if ws is None:
        return SCENE_DIR
    slot = _project(ws) / "scene"
    return slot if slot.is_dir() else ws / "scene"


def files_missing(exhibit: str = DEFAULT) -> list[str]:
    """The files without which the animals live in a stand-in place, not in the one drawn."""
    return [f for f in EXHIBITS[exhibit].files if not (built_scene() / f).exists()]


def missing(opts: argparse.Namespace, exhibit: str = DEFAULT) -> str | None:
    """What the engine needs and does not have, or None when it can start."""
    if opts.engine == "fake":
        return None
    try:
        exe, proj = _paths()
    except FileNotFoundError as e:
        return str(e)
    for what, p in (("Unreal", exe), ("the project", proj / "Aquarium.uproject"),
                    ("the built plug-in", proj / "Plugins" / "SMAquarium" / "Binaries" / "Win64" / "UnrealEditor-SMAquarium.dll"),
                    ("the built scene", proj / "Content" / (EXHIBITS[exhibit].map.removeprefix("/Game/") + ".umap"))):
        if not p.exists():
            return f"{what} is not there: {p}"
    return None


def command(opts: argparse.Namespace, run: str, exhibit: str = DEFAULT) -> tuple[list[str], Path]:
    """(argv, working directory) that start the engine."""
    link = f"127.0.0.1:{opts.link_port}"
    if opts.engine == "fake":
        return [sys.executable, "-m", "aquarium.tools.fake_engine", "run", "--link", link, "--run", run,
                "--map", EXHIBITS[exhibit].map], REPO
    exe, proj = _paths()
    logs = proj.parents[1] / "logs"
    logs.mkdir(exist_ok=True)
    args = [str(exe), _win(proj / "Aquarium.uproject"), EXHIBITS[exhibit].map, "-game", "-RenderOffscreen", "-unattended",
            "-nosplash", "-nosound", "-NoVerifyGC", "-NoLiveCoding", "-NoP4", f"-AbsLog={_win(logs / 'aquarium.log')}",
            f"-SMLink={link}", f"-SMRun={run}",
            "-ExecCmds=DisableAllScreenMessages"]             # its red warnings (memory, shaders) would be on the TV
    if opts.adapter is not None:
        args.append(f"-graphicsadapter={opts.adapter}")
    if opts.cvar:
        args.append("-dpcvars=" + ",".join(opts.cvar))
    return args, proj             # a Windows folder: interop refuses a UNC working directory


def _win(p: Path) -> str:
    return subprocess.run(["wslpath", "-w", str(p)], capture_output=True, text=True, check=True).stdout.strip()
