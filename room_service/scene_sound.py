"""scene_sound: the sound a scene makes, made because the scene is on a screen and for no other reason (owner, 22 Dec:
"the sound is originally generated as a function of what is playing, notwithstanding where it gets emitted ... it's
kinda like karaoke: there's a machinery that does sound generation; you need something similar for fire, but it must
be TIED to the scene control").

**What makes a sound.** A scene's plug-in (SOUNDS: plug-in -> its sound's generator). Today: ``log_fire`` -> ``fire``
(smsound/fire.py), so every fireplace has it: each is a scene of its own, drawn by that plug-in.

**What starts and ends it.** Screen control (screens.py), which alone decides what each screen shows. Whenever a
screen's controller changes (its ``changed`` signal: a session started, replaced, patched, dropped, the screen back to
art) or the renderer says something of a session (a transition, a state, its end), this reads the renderer's sessions
once and holds exactly one sound per session that (a) screen control has live on a screen and (b) is showing a scene
with a sound. Nothing else creates one: with no such session there is no sound, and no address to fetch one from.

**The sound itself.** Each is the scene's own: ``/audio/scene/<session id>.wav`` (audio_files.py), mixed live to that
session's fire (its fireplace, size, sparks, and the fire as it burns: FireState, from the session's summary, re-read
every FOLLOW_S while a sound exists and never otherwise). The stream ends when the session stops showing the scene.

**Where it is heard** is not decided here: ``on_change`` hands the sounds to the app's output choice for them
(adapters/ambience.py, the room's ``ambience.fire`` row: the screen showing the fire, another output, or nowhere),
which can place a sound that exists and can never make one.
"""
from __future__ import annotations

import asyncio
import logging
from typing import Any, Awaitable, Callable, Optional

from smsound.fire import FireState

log = logging.getLogger("room_service.scene_sound")

#: the plug-in that draws the scene -> the sound it makes
SOUNDS = {"log_fire": "fire"}
FOLLOW_S = 1.0
SETTLE_S = 0.15
EVENTS = ("session.transition", "session.state", "session.ready", "session.ended", "session.error", "session.held")


def fire_state(s: dict) -> FireState:
    """The fire in a log-fire session's summary: its settings (scene_params: style, fire_size, crackle) and the fire as
    it is now (scene_state: flare, 1 when a log goes on, decaying over ~10 s; and its size: ``flames``, the flames
    now x the brick hearth burning well as laid at its default size, which the sound follows directly; where the
    scene doesn't publish that, fire_size x ``power``, 1.0 = this fire burning as laid)."""
    p = s.get("scene_params") or {}
    live = s.get("scene_state") or {}
    size = float(p.get("fire_size", 0.5))
    power = live.get("power")
    if isinstance(power, (int, float)):
        size *= float(power)
    flare, flames = live.get("flare"), live.get("flames")
    return FireState(style=str(p.get("style") or "hearth"), size=size, sparks=float(p.get("crackle", 0.4)),
                     flare=float(flare) if isinstance(flare, (int, float)) else 0.0,
                     flames=float(flames) if isinstance(flames, (int, float)) and not isinstance(flames, bool)
                     else None)


class SceneSounds:
    def __init__(self, controllers: dict[str, Any], list_sessions: Callable[[], Awaitable[list[dict]]],
                 on_change: Callable[[dict[str, dict]], Awaitable[None]],
                 plugin_of: Callable[[Any], Any] = lambda scene: scene) -> None:
        """plugin_of: a scene's name -> the plug-in that draws it (a bare source is its own)."""
        self.controllers = controllers
        self.plugin_of = plugin_of
        self.list_sessions = list_sessions
        self.on_change = on_change
        self.live: dict[str, dict] = {}          # session id -> {"screen", "sound", "state": FireState}
        self._kick = asyncio.Event()
        self._tasks: list[asyncio.Task] = []

    # -- wiring
    def start(self, stream: Any = None) -> None:
        loop = asyncio.get_running_loop()
        if stream is not None:
            stream.on_event(self.on_stream_event)
        self._tasks = [loop.create_task(self._watch(c)) for c in self.controllers.values()]
        self._tasks.append(loop.create_task(self._run()))
        self.kick()

    async def stop(self) -> None:
        for t in self._tasks:
            t.cancel()
        self._tasks = []

    def kick(self) -> None:
        self._kick.set()

    def on_stream_event(self, evt: dict) -> None:
        if evt.get("type") in EVENTS:
            self.kick()

    async def _watch(self, c: Any) -> None:
        while True:
            await c.changed.wait()
            self.kick()

    # -- what the sounds' consumers ask
    def has(self, session: str) -> bool:
        return session in self.live

    def state(self, session: str) -> Callable[[], FireState]:
        """A state() for smsound.fire's reader: this session's fire, the last known once it has gone."""
        last = [FireState()]

        def state() -> FireState:
            s = self.live.get(session)
            if s is not None:
                last[0] = s["state"]
            return last[0]
        return state

    # -- the one loop
    def _shown(self) -> dict[str, str]:
        """session id -> screen, for the sessions screen control has live on a screen."""
        out: dict[str, str] = {}
        for c in self.controllers.values():
            s = getattr(c, "session", None)
            if getattr(c, "layer", None) == "live" and isinstance(s, dict) and s.get("id") and not s.get("gone"):
                out[str(s["id"])] = c.id
        return out

    async def _run(self) -> None:
        while True:
            if self.live:                                   # a sound exists: follow its fire
                try:
                    await asyncio.wait_for(self._kick.wait(), FOLLOW_S)
                except asyncio.TimeoutError:
                    pass
            else:
                await self._kick.wait()
            await asyncio.sleep(SETTLE_S)                   # a burst of changes is one look
            self._kick.clear()
            try:
                await self.reconcile()
            except asyncio.CancelledError:
                raise
            except Exception:                               # noqa: BLE001 - never let the sounds' loop die
                log.exception("scene sounds: not brought up to date")

    async def reconcile(self) -> None:
        shown = self._shown()
        want: dict[str, dict] = {}
        if shown:
            try:
                sessions = await asyncio.wait_for(self.list_sessions(), 2.0)
            except Exception as e:                          # noqa: BLE001 - the renderer didn't answer: keep those
                log.debug("scene sounds: sessions not read (%s)", e)   # screen control still has live
                sessions = None
            if sessions is None:
                want = {sid: s for sid, s in self.live.items() if sid in shown}
            else:
                for s in sessions:
                    sid = str(s.get("session") or "")
                    sound = SOUNDS.get(self.plugin_of(s.get("current_scene") or s.get("scene")))
                    if sid in shown and sound and s.get("state") not in ("ended", "failed"):
                        want[sid] = {"screen": shown[sid], "sound": sound, "state": fire_state(s)}
        changed = {k: (v["screen"], v["sound"]) for k, v in want.items()} != \
                  {k: (v["screen"], v["sound"]) for k, v in self.live.items()}
        self.live = want
        if changed:
            log.info("scene sounds: %s", ", ".join(f"{v['sound']} on {v['screen']} ({k})" for k, v in want.items())
                     or "none")
            await self.on_change({k: {"screen": v["screen"], "sound": v["sound"]} for k, v in want.items()})


def make(svc: Any, on_change: Callable[[dict[str, dict]], Awaitable[None]]) -> SceneSounds:
    async def sessions() -> list[dict]:
        got = await svc.stream.list_sessions()
        await svc.screens.refresh_catalog()              # (cached: what draws each scene, for plugin_of)
        return got if isinstance(got, list) else []

    def plugin_of(scene: Any) -> Any:
        presets = ((svc.stream.cached_catalog() or {}).get("presets") or {}).get("scenes") or {}
        return (presets.get(scene) or {}).get("source") or scene if isinstance(scene, str) else None
    return SceneSounds(svc.screens.controllers, sessions, on_change, plugin_of)

