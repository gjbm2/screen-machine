"""The fires on the screens, as the fire's sound needs them (smsound/fire.py FireState): read from the renderer's
sessions (stream_service GET /api/sessions) once a second while a fire's sound is being sent, and never otherwise.

Each log-fire session gives its fireplace and settings (scene_params: style, fire_size, crackle) and, where the scene
publishes it, the fire as it is now (scene_state: power, 1.0 = the fire burning as laid; flare, 1 when a log goes
on, decaying over ~10 s). The sound's size is fire_size x power. A sound follows one screen's fire (?screen=), or the
fire on any screen of a room (?room=, rooms.json), or any fire; with no fire to follow it keeps the last one it had
(the defaults until then), so a gap in the renderer never makes the sound jump.
"""
from __future__ import annotations

import asyncio
import logging
import time
from typing import Any, Awaitable, Callable, Optional

import smconfig
from smsound.fire import FireState

log = logging.getLogger("room_service.fire_watch")

SCENE = "log-fire"
POLL_S = 1.0


def _is_fire(s: dict) -> bool:
    return s.get("state") not in ("ended", "failed") and SCENE in (s.get("current_scene"), s.get("scene"))


def state_of(s: dict) -> FireState:
    p = s.get("scene_params") or {}
    live = s.get("scene_state") or {}
    size = float(p.get("fire_size", 0.5))
    power = live.get("power")
    if isinstance(power, (int, float)):
        size *= float(power)
    return FireState(style=str(p.get("style") or "hearth"), size=size,
                     sparks=float(p.get("crackle", 0.4)),
                     flare=float(live.get("flare") or 0.0) if isinstance(live.get("flare"), (int, float)) else 0.0)


class FireWatch:
    def __init__(self, list_sessions: Callable[[], Awaitable[list[dict]]]) -> None:
        self.list_sessions = list_sessions
        self.sessions: list[dict] = []
        self.users = 0
        self._task: Optional[asyncio.Task] = None
        self._last: dict[str, FireState] = {}

    def follow(self, screen: Optional[str] = None, room: Optional[str] = None) -> Callable[[], FireState]:
        """A state() for smsound.fire's reader: the fire on ``screen``, else on ``room``'s screens, else any."""
        key = f"screen:{screen}" if screen else f"room:{room}" if room else "any"
        screens: Optional[set[str]] = {screen} if screen else None
        if screens is None and room:
            try:
                screens = set((smconfig.rooms().get(room) or {}).get("screens") or [])
            except (OSError, ValueError):
                screens = set()

        def state() -> FireState:
            fires = [s for s in self.sessions if _is_fire(s)]
            mine = [s for s in fires if screens is None or s.get("screen") in screens] or ([] if screen else fires)
            if mine:
                self._last[key] = state_of(mine[0])
            return self._last.get(key) or FireState()
        return state

    def open(self) -> None:
        self.users += 1
        if self._task is None or self._task.done():
            self._task = asyncio.get_running_loop().create_task(self._run())

    def close(self) -> None:
        self.users = max(0, self.users - 1)

    async def _run(self) -> None:
        while self.users > 0:
            try:
                self.sessions = await asyncio.wait_for(self.list_sessions(), 2.0)
            except Exception as e:                         # noqa: BLE001 - the renderer away: keep the last
                log.debug("fire watch: sessions not read (%s)", e)
            await asyncio.sleep(POLL_S)
        self._task = None


def make(svc: Any) -> FireWatch:
    async def sessions() -> list[dict]:
        stream = getattr(svc, "stream", None)
        if stream is None:
            return []
        got = await stream.list_sessions()
        return got if isinstance(got, list) else []
    return FireWatch(sessions)
