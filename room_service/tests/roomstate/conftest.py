"""fsync costs ~20 ms per state write on this disk; the tests check atomic replacement and content, not power-loss
durability, so they skip it."""

import sys as _sys
from pathlib import Path as _Path

_sys.path.insert(0, str(_Path(__file__).resolve().parents[3]))
from smconfig import isolate as _isolate  # noqa: E402  cut off from the house, first (smconfig/isolate.py)

_isolate.isolate()

import os

import pytest


@pytest.fixture(autouse=True)
def _no_fsync(monkeypatch):
    monkeypatch.setattr(os, "fsync", lambda fd: None)
