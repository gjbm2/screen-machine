"""The service's flags (deployments/<id>/services/sm-aquarium.env, passed by scripts/ctl) and where the engine is."""
from __future__ import annotations

import argparse
import importlib
import logging
import math
import re
import runpy
import socket
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path

import smconfig

from .views import SCALE
from .world import EVENTS

log = logging.getLogger("aquarium.config")

REPO = smconfig.REPO_ROOT
SCENE_DIR = REPO / "aquarium" / "scene"
EXHIBIT_DIR = Path(__file__).resolve().parents[1] / "exhibits"       # one record file a scene (its README)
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
    light: str | None = None                        # or "module:Class" of its own light, made with the location: what daylight.Day does (service/glow.py)
    scale: float = 1.0                              # room metres to world metres
    eye_back: float | None = None                   # room metres from the glass, and below the pane's middle; None: views.py's own
    eye_drop: float | None = None
    eye_strength: float | None = None               # 0: each screen seen by somebody in front of it; 1: all from the room's one eye; None: --eye-strength
    around: dict | None = field(default=None, hash=False)     # {at: [x, y, z], turn: 90}: a room's screens look at one place (world metres) from sides so many degrees apart; None: along the wall
    lines: int | None = None                        # the picture's height as it is drawn, before the upscaler; None: --resolution of the view's
    size: tuple[int, int] | None = None             # its views' own size while a card draws one screen alone: "3840x2160"; None: --size
    hdr: bool = True                                # may be drawn in HDR for a screen that asks; False: a level with its tone curve off, which has no light past white to show
    render: dict = field(default_factory=dict, hash=False)      # its own values for settings in aq_quality.py; the next scene puts them back


DEFAULT = "reef"
_REEF = Exhibit(DEFAULT, "/Game/Aquarium/Reef", "the coral reef", events=EVENTS, files=("reef.json", "reef_sdf.npz"), day="day.yaml", scale=SCALE, size=(3840, 2160))
_FIELDS = set(Exhibit.__dataclass_fields__) - {"name"}


def _named(value):
    """A record's value given as "module:name": the number or tuple of that name, or what the function of that name returns. Anything else: itself."""
    if not (isinstance(value, str) and re.fullmatch(r"[A-Za-z_][\w.]*:[A-Za-z_]\w*", value)):
        return value
    module, name = value.split(":")
    got = getattr(importlib.import_module(module), name)
    return got() if callable(got) else got


def quality() -> dict[str, dict]:
    """name -> console variables: the same table that the clips and the bench are made with."""
    return runpy.run_path(str(REPO / "aquarium" / "unreal" / "Python" / "aq_quality.py"))["QUALITY"]


def put_back() -> dict:
    """What the engine has by itself for the other settings that a scene's record may change."""
    return runpy.run_path(str(REPO / "aquarium" / "unreal" / "Python" / "aq_quality.py"))["PUT_BACK"]


def _around(v) -> dict:
    try:
        at, turn = [float(x) for x in v["at"]], float(v["turn"])
        if set(v) == {"at", "turn"} and len(at) == 3 and at[2] < 0 < turn <= 180 and all(map(math.isfinite, at)):
            return {"at": at, "turn": turn}
    except (KeyError, TypeError, ValueError):
        pass
    raise ValueError(f"around is {{at: [x, y, z], turn: degrees}}, a place behind the glass (z below 0, world metres) and an angle up to 180, not {v!r}")


def load_exhibit(path: Path) -> Exhibit:
    """One scene's record file (aquarium/exhibits/README.md). ValueError says what is wrong with it."""
    d = smconfig.read_data(path)
    if not isinstance(d, dict) or not isinstance(d.get("map"), str):
        raise ValueError("it must be a mapping with a map, the level the engine opens")
    if unknown := set(d) - _FIELDS - {"eye"}:
        raise ValueError(f"it has {sorted(unknown)}, and a record has only {sorted(_FIELDS | {'eye'})}")
    if "eye" in d:
        d["eye_back"], d["eye_drop"] = _named(d.pop("eye"))
    d["events"], d["files"] = tuple(_named(d.get("events") or ())), tuple(d.get("files") or ())
    d["scale"] = float(_named(d.get("scale", 1.0)))
    for k in ("eye_back", "eye_drop"):
        d[k] = None if d.get(k) is None else float(d[k])
    for k in ("label", "world", "cast", "day"):
        if d.get(k) is not None and not isinstance(d[k], str):
            raise ValueError(f"{k} must be text")
    if not isinstance(d.get("hdr", True), bool):
        raise ValueError("hdr is true or false")
    if not all(isinstance(x, str) for x in (*d["events"], *d["files"])):
        raise ValueError("events and files must be names")
    if d.get("around") is not None:
        d["around"] = _around(d["around"])
    d["lines"] = None if d.get("lines") is None else int(d["lines"])
    d["size"] = None if d.get("size") is None else tuple(int(n) for n in str(d["size"]).split("x"))
    if odd := set(d.get("render") or {}) - {k for q in quality().values() for k in q} - set(put_back()):
        raise ValueError(f"render has {sorted(odd)}, and only what every scene is given (aq_quality.py) is put back after it")
    return Exhibit(name=path.stem, **{k: v for k, v in d.items() if v is not None or k in ("day", "eye_back", "eye_drop")})


def load_exhibits(folder: Path = EXHIBIT_DIR) -> tuple[dict[str, Exhibit], dict[str, str]]:
    """(name -> record, file name -> why it was left out). The default scene first, and always there: a scene's bad file never stops another scene."""
    found, left_out = {}, {}
    for path in sorted(folder.glob("*.yaml"), key=lambda p: (p.stem != DEFAULT, p.stem)):
        try:
            found[path.stem] = load_exhibit(path)
        except Exception as e:                       # a typing slip in one scene's file
            left_out[path.name] = f"{type(e).__name__}: {e}"
            log.error("the scene record %s is left out: %s", path, left_out[path.name])
    if DEFAULT not in found:
        log.error("no usable record for %s in %s: its built-in one is used", DEFAULT, folder)
        found = {DEFAULT: _REEF, **found}
    return found, left_out


EXHIBITS, LEFT_OUT = load_exhibits()


def parse(argv: list[str] | None = None) -> argparse.Namespace:
    ap = argparse.ArgumentParser(prog="python -m aquarium.service", description="The aquarium (docs/AQUARIUM.md)")
    ap.add_argument("--port", type=int, required=True)
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--link-port", type=int, default=None, help="default: the deployment's ports.aquarium_link")
    ap.add_argument("--link-host", default=None, help="where the link listens; default: this Linux's own address on Windows' private network")
    ap.add_argument("--engine", choices=["unreal", "fake"], default="unreal", help="fake: aquarium/tools/fake_engine.py")
    ap.add_argument("--editor", action="store_true", help="draw with the Unreal editor, also when the slot has its own packaged program")
    ap.add_argument("--size", type=_size, default=(2560, 1440), help="render size of a view, WxH")
    ap.add_argument("--size-shared", type=_size, default=None, help="... of each view when several are open; default: the same")
    ap.add_argument("--fps", type=int, default=60)
    ap.add_argument("--resolution", type=float, default=0.5, help="render fraction the upscaler starts from")
    ap.add_argument("--quality", choices=list(quality()), default="laptop", help="which settings of unreal/Python/aq_quality.py")
    ap.add_argument("--bitrate-mbps", type=float, default=120.0)
    ap.add_argument("--bitrate-hdr-mbps", type=float, default=80.0, help="of all views in HDR together: they may go to their TVs as they are, over the house's network")
    ap.add_argument("--sent-hdr", type=_size, default=None, help="the size an HDR view is sent at, WxH, if larger than it is drawn: it goes to the TV as it "
                    "is, so the engine scales it up and sharpens it itself. Default: as drawn")
    ap.add_argument("--preset-hdr", type=int, choices=range(1, 8), default=4, help="NVENC's preset for HDR views, 1 the fastest")
    ap.add_argument("--idle-s", type=float, default=600.0, help="stop the engine this long after the last viewer")
    ap.add_argument("--priority", choices=PRIORITIES, default="BelowNormal", help="the engine's, on Windows' processor")
    ap.add_argument("--start-s", type=float, default=300.0, help="give up on a start after this long")
    ap.add_argument("--change-s", type=float, default=45.0, help="another scene: the running engine opens its map itself, and is stopped "
                    "and started instead if no picture has come after this long; 0: always stop and start")
    ap.add_argument("--eye-strength", type=float, default=0.5, help="0: each screen straight on; 1: the true shared eye")
    ap.add_argument("--cvar", action="append", default=[], metavar="NAME=VALUE", help="engine console variable, at start-up")
    ap.add_argument("--arg", action="append", default=[], help="one more argument for Unreal, as it is (--arg=-trace=cpu,gpu,frame: to profile it)")
    ap.add_argument("--adapter", type=int, action="append", default=[], help="which graphics card draws (its number in Unreal's log, \"Found D3D12 "
                    "adapter\"); default: Unreal's own choice. Given again for each further card: one engine on each, all in the same world, and a "
                    "screen is drawn on its own card (live.gpu in publish-destinations.json, the same number), or on the first one named here")
    ap.add_argument("--seed", type=int, default=1, help="the world's")
    ap.add_argument("--log-level", default="INFO")
    a = ap.parse_args(argv)
    if a.link_port is None:
        a.link_port = smconfig.port("aquarium_link")
    if a.link_host is None:
        a.link_host = "127.0.0.1" if a.engine == "fake" else _own_address()
    for c in a.cvar:
        if not re.fullmatch(r"[A-Za-z0-9_.]+=[A-Za-z0-9_.+-]+", c):
            ap.error(f"--cvar {c!r} is not NAME=VALUE")
    if len(set(a.adapter)) < len(a.adapter):
        ap.error("--adapter names a card twice: one engine on each")
    return a


def cards() -> dict[str, int]:
    """The graphics card of each live screen that says one."""
    return {d["id"]: d["live"]["gpu"] for d in smconfig.destinations() if isinstance(d.get("live"), dict) and isinstance(d["live"].get("gpu"), int)}


def _own_address() -> str:
    """This Linux's address on the network that only Windows shares with it (WSL's NAT). Not 127.0.0.1: Windows carries that through one
    relay process (wslrelay), which fell behind the video and, once jammed by an engine that died sending, took new engines' calls and
    passed nothing on (24 Dec: no picture at all until the port was closed)."""
    try:
        mode = subprocess.run(["wslinfo", "--networking-mode"], capture_output=True, text=True, timeout=5).stdout.strip()
        if mode == "nat":
            with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
                s.connect(("192.0.2.1", 9))                    # sends nothing: it only asks which address would be used
                return s.getsockname()[0]
    except (OSError, subprocess.SubprocessError):
        pass
    return "127.0.0.1"


def _size(s: str) -> tuple[int, int]:
    m = re.fullmatch(r"(\d{3,4})x(\d{3,4})", s)
    if not m or int(m[1]) % 2 or int(m[2]) % 2:
        raise argparse.ArgumentTypeError(f"{s!r} is not WxH in even numbers")
    return int(m[1]), int(m[2])


# ---------------------------------------------------------------- the engine

SLOTS = ("Live_a", "Live_b")                          # aquarium/tools/publish.py
PROGRAM = Path("Program") / "Aquarium" / "Binaries" / "Win64" / "Aquarium.exe"     # in a slot: its packaged program (tools/slot_program.py)


def program(proj: Path, opts: argparse.Namespace) -> Path | None:
    """The slot's own packaged program, or None: then the editor draws the slot, as it did before there was one."""
    exe = proj / PROGRAM
    return exe if not opts.editor and exe.exists() else None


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
    editor = () if program(proj, opts) else (
        ("Unreal", exe), ("the project", proj / "Aquarium.uproject"),
        ("the built plug-in", proj / "Plugins" / "SMAquarium" / "Binaries" / "Win64" / "UnrealEditor-SMAquarium.dll"))
    for what, p in (*editor, ("the built scene", proj / "Content" / (EXHIBITS[exhibit].map.removeprefix("/Game/") + ".umap"))):
        if not p.exists():
            return f"{what} is not there: {p}"
    return None


def command(opts: argparse.Namespace, run: str, exhibit: str = DEFAULT, adapter: int | None = None, log_name: str = "aquarium.log") -> tuple[list[str], Path]:
    """(argv, working directory) that start an engine, on one graphics card."""
    link = f"{opts.link_host}:{opts.link_port}"
    if opts.engine == "fake":
        return [sys.executable, "-m", "aquarium.tools.fake_engine", "run", "--link", link, "--run", run,
                "--map", EXHIBITS[exhibit].map], REPO
    exe, proj = _paths()
    logs = proj.parents[1] / "logs"
    logs.mkdir(exist_ok=True)
    own = program(proj, opts)
    start = [str(own), EXHIBITS[exhibit].map] if own else [
        str(exe), _win(proj / "Aquarium.uproject"), EXHIBITS[exhibit].map, "-game", "-NoVerifyGC", "-NoLiveCoding", "-NoP4",
        "-AssetGatherAll=false"]  # else every start reads the heads of 10,000 packages first: 2 s, or 20 to 35 when they are not in memory
    args = [*start, "-RenderOffscreen", "-unattended", "-nosplash", "-nosound", f"-AbsLog={_win(logs / log_name)}",
            f"-SMLink={link}", f"-SMRun={run}",
            "-ExecCmds=DisableAllScreenMessages"]             # its red warnings (memory, shaders) would be on the TV
    if adapter is not None:
        args.append(f"-graphicsadapter={adapter}")
    if opts.cvar:
        args.append("-dpcvars=" + ",".join(opts.cvar))
    args += [a.replace("{card}", str(adapter)) for a in opts.arg]
    return args, proj             # a Windows folder: interop refuses a UNC working directory


def _win(p: Path) -> str:
    return subprocess.run(["wslpath", "-w", str(p)], capture_output=True, text=True, check=True).stdout.strip()


if __name__ == "__main__":                            # python -m aquarium.service.config: the scenes found, and the files left out
    for e in EXHIBITS.values():
        print(e)
    for name, why in LEFT_OUT.items():
        print(f"LEFT OUT {name}: {why}")
    sys.exit(1 if LEFT_OUT else 0)
