"""Shared paths for the aquarium renderer test (aquarium/README.md).

Everything binary (engines, fetched and generated assets, renders) lives in the Windows-side workspace named by the
deployment's ``host.aquarium_workspace``: the engines run on Windows and read it there. Git holds only the code, the
engine projects and the scene layout.
"""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
AQ = REPO / "aquarium"
sys.path.insert(0, str(REPO))

import smconfig  # noqa: E402

_dep = smconfig.load()


def workspace() -> Path:
    p = _dep.host_path("aquarium_workspace")
    if p is None:
        raise SystemExit("this deployment has no host.aquarium_workspace (deployment.yaml)")
    p.mkdir(parents=True, exist_ok=True)
    return p


def assets() -> Path:
    p = workspace() / "assets"
    p.mkdir(parents=True, exist_ok=True)
    return p


def draft(name: str) -> str:
    """``scene`` or ``framework``: the reef that is built and published, or with AQ_DRAFT=<word> set, one in the making beside it."""
    return f"{name}_{d}" if (d := os.environ.get("AQ_DRAFT")) else name


def renders() -> Path:
    p = workspace() / "renders"
    p.mkdir(parents=True, exist_ok=True)
    return p


def host_tool(key: str) -> Path:
    p = _dep.host_path(key)
    if p is None:
        raise SystemExit(f"this deployment has no host.{key} (deployment.yaml)")
    return p


def win(p: Path) -> str:
    """A WSL path as the Windows side spells it (the engines are Windows programs)."""
    return subprocess.run(["wslpath", "-w", str(p)], capture_output=True, text=True, check=True).stdout.strip()
