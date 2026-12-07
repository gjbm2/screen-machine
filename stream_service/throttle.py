"""Throttle GPU: a switch on the Room page (owner, 4 Dec, after the overnight soak: the P4000 cannot hold 4K60 with
the lively modes' heavy effects and scenes; "make behaviour ... dependent on a user-controllable toggle ... leave it
off for now, but then I can flip on 'throttle gpu' if I need to on the night").

Off (as it starts): nothing changes.  On: the auto-directors pick the plug-ins that are heavy on the room's slowest
GPU far less often.  Heavy = the calibration's p95 there (4K ms, scaled to the session's pixels) at or over
``effect_ms`` for an effect, ``scene_ms`` for a scene's source; a heavy plug-in's pick weight is multiplied by
``weight``.  A plug-in the owner rated ``spare_stars`` or more in the Library keeps its place (owner, 4 Dec: "which
wouldn't get used? any of them high * number?").  Nothing is banned (owner, 21 Oct: "degrade, never refuse"): a
person may still pick anything, and the director rarely.  It changes the picks that follow; what is on screen stays.

The numbers are config: throttle_gpu.json beside ratings.json in the --config-dir, hot-reloaded (a missing file or a
bad value keeps the default below for that entry).  The switch itself is state, not config: STATE_DIR/throttle_gpu.json,
so a restart keeps it.  GET/PUT /api/throttle (server.py); no auth.
"""
from __future__ import annotations

import json
import logging
import math
import os
import pathlib
import threading
import time
from typing import Any, Optional

log = logging.getLogger("stream_service.throttle")

STATE_DIR = pathlib.Path(os.environ.get("STREAM_STATE_DIR") or "~/.local/state/screen-machine/stream").expanduser()
FILE_NAME = "throttle_gpu.json"
# The cut-offs told to the owner on 4 Dec with the counts behind them (on the P4000: 43 of 251 effects at 4 ms or
# more, 78 of 492 scene sources at 8 ms or more), and "picked a tenth as often".
DEFAULTS = {"effect_ms": 4.0, "scene_ms": 8.0, "weight": 0.1, "spare_stars": 3}
CHECK_S = 1.0
KINDS = {"source": "scene", "scene": "scene", "effect": "effect"}


def parse_table(raw: Any) -> dict:
    """``{"effect_ms", "scene_ms", "weight", "spare_stars"}`` -> the full table (the default for anything bad)."""
    out = dict(DEFAULTS)
    if not isinstance(raw, dict):
        return out
    for k in ("effect_ms", "scene_ms"):
        v = raw.get(k)
        if isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) and v > 0:
            out[k] = float(v)
    v = raw.get("weight")
    if isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) and 0 < v <= 1:
        out["weight"] = float(v)                     # never 0: nothing is banned
    v = raw.get("spare_stars")
    if isinstance(v, int) and not isinstance(v, bool) and 1 <= v <= 6:
        out["spare_stars"] = v                       # 6: no rating spares a plug-in
    return out


class Throttle:
    def __init__(self, table_path: Optional[pathlib.Path] = None, state_path: Optional[pathlib.Path] = None,
                 override_path: Optional[pathlib.Path] = None):
        self.table_path = pathlib.Path(table_path) if table_path is not None else None
        # this machine's numbers over the shared table (the deployment's live/throttle_gpu.json; owner, 7 Dec)
        self.override_path = pathlib.Path(override_path) if override_path is not None else None
        self.state_path = pathlib.Path(state_path) if state_path is not None else None
        self.lock = threading.Lock()
        self.on = False
        self.at: Optional[float] = None              # wall time of the last flip
        self.rev = 0                                 # bumped on a flip or a new table: kept weights are stale
        self._table = dict(DEFAULTS)
        self._table_mtime: Any = -1
        self._checked = -1e9
        self._load_state()

    def _load_state(self) -> None:
        if self.state_path is None or not self.state_path.exists():
            return
        try:
            raw = json.loads(self.state_path.read_text())
            self.on = raw.get("on") is True
            at = raw.get("at")
            self.at = float(at) if isinstance(at, (int, float)) and not isinstance(at, bool) else None
        except (OSError, ValueError, AttributeError) as e:
            log.warning("throttle: %s unreadable (%s); off", self.state_path, e)
        if self.on:
            log.info("throttle GPU: on (kept from before the restart)")

    def table(self) -> dict:
        now = time.monotonic()
        with self.lock:
            if now - self._checked < CHECK_S or self.table_path is None:
                return self._table
            self._checked = now
            def mt(p: Optional[pathlib.Path]) -> Any:
                try:
                    return p.stat().st_mtime if p is not None else None
                except OSError:
                    return None
            m: Any = (mt(self.table_path), mt(self.override_path))
            if m != self._table_mtime:
                self._table_mtime = m
                new = dict(DEFAULTS)
                try:
                    raw: dict = {}
                    for p in (self.table_path, self.override_path):
                        if p is not None and mt(p) is not None:
                            got = json.loads(p.read_text())
                            raw.update(got if isinstance(got, dict) else {})
                    new = parse_table(raw)
                except (OSError, ValueError):
                    new = self._table            # being rewritten: keep the last good table
                if new != self._table:
                    self._table = new
                    self.rev += 1
            return self._table

    def set(self, on: bool) -> None:
        """Flip the switch and keep it (atomically; a failed write still flips it for this run)."""
        with self.lock:
            if on == self.on:
                return
            self.on, self.at = on, time.time()
            self.rev += 1
            data = json.dumps({"on": self.on, "at": self.at}) + "\n"
        log.info("throttle GPU: %s", "on (heavy plug-ins on the room's slowest GPU are picked far less often)" if on
                 else "off")
        if self.state_path is None:
            return
        try:
            self.state_path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.state_path.with_suffix(".tmp")
            tmp.write_text(data)
            tmp.replace(self.state_path)
        except OSError as e:
            log.warning("throttle: could not write %s (%s)", self.state_path, e)

    def heavy(self, kind: str, cost_ms: float) -> bool:
        """Is a plug-in of this kind heavy at this calibrated cost (ms a frame at the session's pixels)?"""
        k = KINDS.get(kind)
        return k is not None and cost_ms >= self.table()[f"{k}_ms"]

    def weight(self, kind: str, cost_ms: float, stars: int = 0) -> float:
        """x a plug-in's auto-pick weight: 1.0 while off, for a light one, or for one rated spare_stars or more."""
        if not self.on:
            return 1.0
        t = self.table()
        if stars >= t["spare_stars"] or not self.heavy(kind, cost_ms):
            return 1.0
        return t["weight"]


def default_store(config_dir: Optional[Any] = None) -> Throttle:
    from .switches import deployment_override
    return Throttle(pathlib.Path(config_dir) / FILE_NAME if config_dir is not None else None, STATE_DIR / FILE_NAME,
                    deployment_override(config_dir, FILE_NAME))
