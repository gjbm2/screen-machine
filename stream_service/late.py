"""Late scenes: where a scene was MEASURED running late in live sessions, the director picks it less there.

2 Dec 03:44: song-photos-cube-wall (its scene effect cube_grid ~23 ms a frame on the P4000, with the song's photos and
effects on top) ran north 25% late for a whole song; nothing stopped the director picking it again all night.

Each live session samples, every 2 s (Session._cost_tick), whether the scene on screen is running late: its slots
late (LATE_PCT) or its repeats for an overloaded GPU (REPEAT_SHARE; the fps step's planned repeats are not those), once
it has settled and with no transition in flight.  A late window adds 1 to the scene's score on that GPU, an on-time
one takes RECOVER off; scores halve every HALF_LIFE_S.  The director's weight for the scene there is
0.5 ** (score / HALF_AT), never under FLOOR (degrade, never refuse: a person may still pick it, the director rarely).
Kept in STATE_DIR/late_scenes.json (saved at most every SAVE_S, off the loop thread), so one bad scene cannot
recur all night, or after a restart.
"""
from __future__ import annotations

import json
import logging
import os
import pathlib
import threading
import time
from typing import Any, Optional

log = logging.getLogger("stream_service.late")

STATE_DIR = pathlib.Path(os.environ.get("STREAM_STATE_DIR") or "~/.local/state/screen-machine/stream").expanduser()
FILE_NAME = "late_scenes.json"
LATE_PCT = 5.0          # a window this late (% of slots) is a late window
REPEAT_SHARE = 0.10     # ... or this share of its slots repeated for an overloaded GPU
RECOVER = 0.2           # an on-time window takes this off
HALF_LIFE_S = 6 * 3600.0
HALF_AT = 3.0           # the weight halves every this much score (3 late windows: 6 s)
FLOOR = 0.05
SCORE_MAX = 30.0
SAVE_S = 60.0


def late_window(win: Optional[dict]) -> Optional[bool]:
    """A 2 s window of the renderer's stats (window_stats) -> late?  None: too little to say."""
    if not isinstance(win, dict):
        return None
    frames = win.get("frames") or 0
    if frames < 20:
        return None
    late = win.get("late_pct") or 0.0
    reps = win.get("repeats") or 0
    return bool(late >= LATE_PCT or reps >= REPEAT_SHARE * frames)


class LateStore:
    def __init__(self, path: Optional[pathlib.Path] = None, clock=time.time):
        self.path = path
        self.clock = clock
        self.lock = threading.Lock()
        self.scores: dict[str, dict[str, list]] = {}   # "gpu<n>" -> scene -> [score, wall t]
        self._dirty = False
        self._saved = 0.0
        self._logged: dict[tuple, float] = {}
        self.load()

    @staticmethod
    def _now_score(e: Any, now: float) -> float:
        try:
            s, t = float(e[0]), float(e[1])
        except (TypeError, ValueError, IndexError):
            return 0.0
        return s * 0.5 ** (max(0.0, now - t) / HALF_LIFE_S)

    def load(self) -> None:
        if self.path is None or not self.path.exists():
            return
        try:
            raw = json.loads(self.path.read_text())
            self.scores = {str(g): {str(n): list(v) for n, v in (d or {}).items()}
                           for g, d in (raw.get("scenes") or {}).items()}
        except (OSError, ValueError, AttributeError, TypeError) as e:
            log.warning("late: %s unreadable (%s); starting empty", self.path, e)

    def note(self, gpu: Any, scene: str, late: bool) -> None:
        """One 2 s window of a settled scene on this GPU."""
        now = self.clock()
        with self.lock:
            d = self.scores.setdefault(f"gpu{gpu}", {})
            s = self._now_score(d.get(scene), now)
            if not late and s <= 0.0:
                return
            s = min(SCORE_MAX, max(0.0, s + (1.0 if late else -RECOVER)))
            if s <= 0.0:
                d.pop(scene, None)
            else:
                d[scene] = [round(s, 3), now]
            self._dirty = True
        w = self.weight(gpu, scene)
        k = (gpu, scene)
        if late and w < 0.5 and self._logged.get(k, 1.0) - w >= 0.2:
            self._logged[k] = w
            log.info("late: %s ran late on GPU %s (measured): the director's weight for it there x%.2f", scene, gpu, w)

    def weight(self, gpu: Any, scene: Optional[str]) -> float:
        if not scene:
            return 1.0
        with self.lock:
            e = (self.scores.get(f"gpu{gpu}") or {}).get(scene)
        if e is None:
            return 1.0
        s = self._now_score(e, self.clock())
        return max(FLOOR, 0.5 ** (s / HALF_AT))

    def snapshot(self) -> dict:
        now = self.clock()
        with self.lock:
            return {g: {n: round(self._now_score(v, now), 2) for n, v in d.items()} for g, d in self.scores.items()}

    def save_due(self) -> bool:
        return self._dirty and self.path is not None and self.clock() - self._saved >= SAVE_S

    def save(self) -> None:
        """Atomically (tmp + rename); call off the loop thread."""
        if self.path is None:
            return
        with self.lock:
            data = json.dumps({"scenes": self.scores}, indent=1, sort_keys=True) + "\n"
            self._dirty, self._saved = False, self.clock()
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.path.with_suffix(".tmp")
            tmp.write_text(data)
            tmp.replace(self.path)
        except OSError as e:
            log.warning("late: could not write %s (%s)", self.path, e)


def default_store() -> LateStore:
    return LateStore(STATE_DIR / FILE_NAME)
