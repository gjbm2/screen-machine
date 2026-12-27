"""A world that is built once and read back at every later start.

Building the reef's took 40 s on a full PC (24 Dec 2026): it reads its shape from C: some twenty times and finds a place for everyone.
The same numbers give the same world, so the finished one is kept, 60 MB, and read back in 0.2 s. It is known by everything it was made
from: the code it imports, the files of aquarium/scene that this code names (not another scene's: somebody is always at work on one), the level's
own files, the seed, the windows and the night. Any trouble: it is built as before.

Only for a class with ``warm()`` (what its first ticks need compiled or read, which a world that is read back has not done) or that says
``kept``: it goes on tick for tick the same after a pickle, and settling it takes seconds (the penguins' 6.5 s, every time: 26 Dec).

The service has every scene's built ahead, slowly, whenever nobody is watching (``lacking``, ``command``): after a change to any of those.
"""
from __future__ import annotations

import hashlib
import json
import logging
import os
import pickle
import re
import sys
import time
from pathlib import Path

import numpy as np

KEPT = Path("~/.cache/screen-machine/aquarium-world")
KEEP = 8                                # the newest: other windows, other nights
REPO = Path(__file__).resolve().parents[3]
SCENES = REPO / "aquarium" / "scene"
OURS = "aquarium."
IMPORT = re.compile(r"^[ \t]*(?:import[ \t]+([^\n#]+)|from[ \t]+([.\w]+)[ \t]+import[ \t]*(\([^)]*\)|[^\n]*))", re.M)
log = logging.getLogger("aquarium.world")


def sources(module: str) -> list[Path]:
    """The files of a module and of all of ours that it imports, theirs too. Read, not run."""
    found: dict[str, Path] = {}
    todo = [module]
    while todo:
        name = todo.pop()
        if name in found or not name.startswith(OURS):
            continue
        at = REPO.joinpath(*name.split("."))
        file = next((f for f in (at.with_suffix(".py"), at / "__init__.py") if f.is_file()), None)
        if file is None:
            continue                    # a name in a module, not a module
        found[name] = file
        package = name if file.name == "__init__.py" else name.rpartition(".")[0]
        for whole, base, names in IMPORT.findall(file.read_text()):
            if whole:
                todo += [n.split()[0] for n in whole.split(",") if n.strip()]
                continue
            if base.startswith("."):
                up = package.split(".")
                up = up[:len(up) - (len(base) - len(base.lstrip(".")) - 1)]
                base = ".".join([*up, *filter(None, [base.lstrip(".")])])
            todo += [base, *(f"{base}.{n}" for n in re.findall(r"(\w+)(?:\s+as\s+\w+)?\s*(?:,|$)", re.sub(r"#.*|[()]", "", names).strip()))]
    return sorted(found.values())


def scene_files(code: list[Path]) -> list[Path]:
    """The files of aquarium/scene that these sources name, "species.json" or 'species'. What a real build opens: test_small_animals.py."""
    text = "\n".join(f.read_text() for f in code)
    return [f for f in sorted(SCENES.iterdir()) if f.is_file() and (f.name in text or re.search(rf"""["']{re.escape(f.stem)}["']""", text))]


def key(module: str, scene_dir, *rest) -> str:
    h = hashlib.sha1(repr((sys.version, np.__version__)).encode())
    code = sources(module)
    for f in code:
        h.update(f.name.encode() + f.read_bytes())
    for f in [*scene_files(code), *(f for f in sorted(Path(scene_dir).iterdir()) if f.is_file())]:
        s = f.stat()
        h.update(repr((f.name, s.st_size, s.st_mtime_ns)).encode())
    h.update(json.dumps(rest, sort_keys=True).encode())
    return h.hexdigest()[:20]


def _file(kind: str, module: str, scene_dir, *rest) -> Path:
    return KEPT.expanduser() / f"{kind}-{key(module, scene_dir, *rest)}.pickle"


def get(kind: str, make, module: str, scene_dir, *rest):
    """(what make() gave now or once before, the bytes of it if it was read back). rest: whatever else it was made from, as JSON has it."""
    t, path = time.monotonic(), None
    try:
        path = _file(kind, module, scene_dir, *rest)
        if path.exists():
            data = path.read_bytes()
            made = pickle.loads(data)
            os.utime(path)
            log.info("%s: read back in %.1f s", kind, time.monotonic() - t)
            return made, data
    except Exception as e:                      # half a file, another numpy, a folder that is not there
        log.warning("%s: not read back (%s: %s): building it", kind, type(e).__name__, e)
    made = make()
    log.info("%s: built in %.1f s", kind, time.monotonic() - t)
    if path:
        try:
            data = pickle.dumps(made, 5)
            path.parent.mkdir(parents=True, exist_ok=True)
            part = path.with_name(f".{path.name}.{os.getpid()}")
            part.write_bytes(data)
            part.replace(path)
            for old in sorted(path.parent.glob(f"{kind}-*.pickle"), key=lambda f: -f.stat().st_mtime)[KEEP:]:
                old.unlink(missing_ok=True)
        except Exception as e:
            log.warning("%s: not kept (%s: %s)", kind, type(e).__name__, e)
    return made, None


def world(name: str, cls, scene_dir, seed: int, views, night: float):
    """cls(scene_dir, seed, views, night=night), or the same one read back."""
    make = lambda: cls(scene_dir, seed, views, night=night)
    kind, warm = _kind(name, cls), hasattr(cls, "warm")
    if kind is None:
        return make()
    w, data = get(kind, make, *_world(name, scene_dir, seed, views, night))
    if data:
        try:
            other = pickle.loads(data)          # one that lives a few ticks for nothing: what they need is then read, and w has not moved
            if warm:
                other.warm()
            for k in range(12):
                other.step()
                other.message(seq=k, time=0.0)
        except Exception as e:                  # noqa: BLE001
            log.warning("%s: read back, but it does not live (%s: %s): building it", kind, type(e).__name__, e)
            return make()
    return w


def _kind(name: str, cls) -> str | None:
    """What its files are called, None: it is never kept. Each scene keeps its own few."""
    if hasattr(cls, "warm"):
        return "world"
    return "scene-" + name.partition(":")[0].rpartition(".")[2] if getattr(cls, "kept", False) else None


def _world(name: str, scene_dir, seed, views, night) -> tuple:
    return name.partition(":")[0], str(scene_dir), name, seed, views, night


def small(scene_dir, seed: int, views) -> list:
    """settled.load() as the service has it, without a world: who there is, for the roster."""
    from aquarium.service.world import settled
    from aquarium.service.world.window import Windows
    return get("settled", lambda: settled.load(scene_dir, seed, windows=Windows(views)), *_small(scene_dir, seed, views))[0]


def _small(scene_dir, seed, views) -> tuple:
    return "aquarium.service.world.settled", str(scene_dir), seed, views


def lacking(name: str, cls, scene_dir, seed: int, views, night: float) -> Path | None:
    """The file the next start would have to do without, and build its world."""
    try:
        kind = _kind(name, cls)
        need = [] if kind is None else [_file(kind, *_world(name, scene_dir, seed, views, night))]
        if kind == "world":
            need.append(_file("settled", *_small(scene_dir, seed, views)))
        return next((f for f in need if not f.exists()), None)
    except OSError:
        return None                             # nothing to build it from, or nowhere to look


def command(name: str, scene_dir, seed: int, views, night: float) -> list[str]:
    """What builds it and keeps it, in a process of its own."""
    return [sys.executable, "-m", "aquarium.service.world.saved", "--world", name, "--scene", str(scene_dir), "--seed", str(seed),
            "--views", json.dumps(views), "--night", repr(night)]


def main() -> None:
    import argparse

    from aquarium.service.world.runner import load
    ap = argparse.ArgumentParser()
    ap.add_argument("--world", required=True)
    ap.add_argument("--scene", required=True)
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--views", type=json.loads, default=None)
    ap.add_argument("--night", type=float, default=0.0)
    a = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    cls = load(a.world)
    if _kind(a.world, cls) == "world":
        small(a.scene, a.seed, a.views)
    world(a.world, cls, a.scene, a.seed, a.views, a.night)


if __name__ == "__main__":
    import smconfig.devices
    smconfig.devices.real("aquarium")          # started by the live service (smconfig/devices.py)
    main()
