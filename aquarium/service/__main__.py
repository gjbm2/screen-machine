"""The aquarium service (docs/AQUARIUM.md): the living tank's world, its Unreal renderer and the video to the screens.

    :8708  link.py        Unreal connects here (state, control, video)
    :8707  this file      /healthz, /api/v1/*, and the scene's WebSocket /v1/view

    a screen connects -> supervisor.py starts Unreal and the world -> Unreal connects -> species, roster, sets, view_open
    -> video -> hub.py -> every viewer of that screen. The last viewer leaves -> view_close, and --idle-s later Unreal ends.

    another scene is asked for while Unreal is up -> the world is swapped -> control op "map": Unreal lets go of its links
    and views, opens the other level and connects again -> species, roster, sets, view_open, as after a start. If it says
    no, or shows nothing within --change-s: Unreal is stopped and started on the other map, as before (supervisor.py, rule 9).

One asyncio loop does everything here; the world runs in its own process (world/runner.py). Started by scripts/ctl, which
gives the port; the flags are in the deployment's services/sm-aquarium.env. Logs go to stderr.
"""
from __future__ import annotations

import asyncio
import contextlib
import json
import logging
import math
import signal
import sys
import time
import uuid

import numpy as np
from aiohttp import WSMsgType, web

import smconfig

from . import config, protocol as P, views
from .breeze import Breeze
from .daylight import RAMP_S, Day
from .hub import Hub, View
from .link import Link
from .supervisor import CHANGING, FAILED, IDLE, LIVE, OFF, STARTING, EngineProcess, Supervisor
from .world import saved
from .world.runner import WorldRunner, load

log = logging.getLogger("aquarium")

TICK_S = 0.25
STATS_S = 5.0
DISK_S = 10.0                   # how old what the status says of the disk may be
HELD_S = 0.25                   # longer than this between two ticks is said in the log
STRANGER_S = 2.5            # an engine of another run called this recently: let it end before starting ours
VIEW_RETRY_S = 5.0
CHANGE_AFTER_S = 1.5        # another scene is wanted: for this long, since a mode brings its screens one after another
SETTLE_S = 0.6              # a level's first pictures are coarse blocks while the detail streams in (0.25 to 0.5 s, 24 Dec): not shown
AHEAD_S = 120.0             # while nobody is watching: is the next start's world still the one that is kept? (world/saved.py)
WORLD_S = 60.0              # nor is a scene whose animals are not there yet and whose water stands still; after so long it is, whatever is wrong
MAP_REPLY_S = 5.0           # the engine says yes or no to "map" at once; the map itself comes later, on a new link
LINK_LOST = "the link was lost"     # link.py's answer for a request whose link went first: here, the engine left before its yes arrived


class NoDay:
    """For a scene whose light stays as its level was built."""
    takes = "daylight"
    built: dict = {}
    sent: dict = {}
    night = 0.0

    def follow(self, value) -> None: ...
    def engine(self, built: dict) -> None: ...
    def step(self, now: float, at_once: bool = False) -> dict: return {}
    def status(self) -> None: return None


class Service:
    def __init__(self, opts):
        self.opts = opts
        self.started = time.monotonic()
        self.hub = Hub(self._ask_key)
        self.exhibit = config.EXHIBITS[config.DEFAULT]          # the scene being shown, on every screen (one engine, one map)
        self.hub.exhibit = self.exhibit.name
        self.another_since: float | None = None                 # when a viewer first wanted another one
        self.first: dict[int, float] = {}                       # view -> when its first frame of this level came (SETTLE_S)
        self.leaving = False                                    # the engine running still shows the scene before this one
        self.link = Link(self)
        self.link.stranger_at = self.started                    # a leftover engine calls within a second or so
        self.proc = EngineProcess(self._command, smconfig.state("logs", "aquarium_engine.log"), on_quit=self._quit,
                                  on_exit=self._exited, on_change=self._swap, priority=opts.priority)
        self.sup = Supervisor(self.proc, self._missing, idle_s=opts.idle_s, start_s=opts.start_s, change_s=opts.change_s)
        self.swap = None                                        # the control link that was asked to open another map, until that map is up
        self.cannot_swap = ""                                   # the run of an engine that has no such op
        self.world: WorldRunner | None = None
        self.world_of: str | None = None                        # the scene it is the world of
        self.worlds = 0                                         # made so far: each one's roster has the next number
        self.sent_epoch: int | None = None                      # the roster the engine has
        self.moving: float | None = None                        # when this engine got its level's first state: from there things move
        self.view_size = opts.size                              # what the open views are drawn at
        self.viewpoint: float | None = None                     # where the viewers say they stand (0: in front of each screen, 1: the room's one eye); None: the scene's own
        self.seen_from: dict[str, float] = {}                   # the same, as each open view was last told it
        self.in_hdr: dict[str, bool] = {}                       # and whether it was asked to draw it in HDR
        self.sets: dict[str, tuple] = {}                        # path -> (value, ramp): applied again to every new engine
        self.day = self._its_day()
        self.settings: dict = {}                                # the scene's own, as its viewers set them: for its world
        self.day_run: str | None = None                         # the engine that the day knows
        self.breeze = Breeze()
        self.changed: set[str] = set()                          # settings that a scene's record has changed in an engine
        self.set_up = False                                     # this engine has the species and the sets
        self.open: set[str] = set()                             # screens whose view the engine has open
        self.syncing = asyncio.Lock()
        self.sync_after = 0.0                                   # a view was refused: not again before this
        self.stats: dict = {}
        self.problems: dict[str, str] = {}                      # what the engine refused
        self.said: tuple | None = None
        self.tasks: set[asyncio.Task] = set()
        self.builder = None                                     # the process that builds the next start's world ahead
        self.disk, self.disk_at, self.looking = self._look(), time.monotonic(), False

    def _look(self) -> dict:
        """What of the scene is on the disk. That is the Windows disk, where one file can take a tenth of a second while the PC is busy: never
        in the loop that carries the video (24 Dec: a few status calls a second stopped the picture for minutes)."""
        name = self.exhibit.name
        return {"of": name, "missing": config.missing(self.opts, name), "scene": str(config.built_scene()), "reef_missing": config.files_missing(name)}

    async def _look_again(self) -> None:
        try:
            self.disk = await asyncio.to_thread(self._look)
        finally:
            self.disk_at, self.looking = time.monotonic(), False

    def _spawn(self, coro) -> None:
        t = asyncio.create_task(coro)
        self.tasks.add(t)
        t.add_done_callback(self._done)

    def _done(self, t: asyncio.Task) -> None:
        self.tasks.discard(t)
        if not t.cancelled() and t.exception():
            log.error("a task failed", exc_info=t.exception())

    # -- the engine's process (the supervisor's hands)

    def _missing(self) -> str | None:
        if time.monotonic() - self.link.stranger_at < STRANGER_S:
            return "making sure no earlier engine is still running"
        return config.missing(self.opts, self.exhibit.name)

    def _command(self):
        run = uuid.uuid4().hex[:12]
        self.link.run, self.open, self.set_up, self.sent_epoch, self.stats, self.problems = run, set(), False, None, {}, {}
        self.leaving, self.swap = False, None
        self.first.clear()
        self.moving = None
        return *config.command(self.opts, run, self.exhibit.name), run

    def _quit(self) -> None:
        if self.link.control:
            self._spawn(self.link.control.request("quit", timeout=5))

    def _swap(self) -> None:
        """The supervisor chose the quick way (rule 9): the engine that is running opens the other scene's map."""
        self.swap = self.link.control
        self._spawn(self._ask_map(self.swap, self.exhibit, self.link.run))

    async def _ask_map(self, control, exhibit, run: str) -> None:
        reply = await control.request("map", map=exhibit.map, timeout=MAP_REPLY_S) if control else {"ok": False, "error": "no engine"}
        why = str(reply.get("error"))
        if reply.get("ok") or why == LINK_LOST or self.swap is not control or exhibit is not self.exhibit:
            return                              # it goes: its link drops now and comes back from the new map (_set_up). Or this is no longer the question
        if "no such op" in why:                 # an engine built before the op: not asked again
            self.cannot_swap = run
        else:
            self.problems["map"] = why
        self.swap = None
        self.sup.change_failed(why)
        self.follow()

    def _exited(self, how: str) -> None:
        self.link.drop()
        self.set_up = False
        self.sup.exited(how)
        self.follow()

    # -- the link

    def control_up(self) -> None:
        self._spawn(self._set_up())

    def control_down(self) -> None:
        self.set_up = False                 # a new link starts bare: species, views and settings are all sent again
        self.open.clear()
        self.sync_after = 0.0
        self.sup.link_lost()

    def told(self, msg: dict) -> None:
        """The engine reports a fault of its own; one with a view has closed that view, so it is opened again."""
        log.warning("the engine says: %s", msg.get("error"))
        self.problems["engine"] = str(msg.get("error"))
        view = self.hub.by_index(msg["view"]) if "view" in msg else None
        if view:
            self.open.discard(view.screen)
            self.sync_after = time.monotonic() + VIEW_RETRY_S

    def state_up(self) -> None:
        self.sent_epoch = None

    def video_up(self, index: int, hello: dict) -> None:
        log.info("video for view %d: %s", index, hello)
        self.hub.source_up(index, hello)

    def video_down(self, index: int) -> None:
        self.hub.source_down(index)

    def video(self, index: int, head: P.Header, au: bytes) -> None:
        if self.leaving:
            return
        now = time.monotonic()
        first = self.first.setdefault(index, now)
        if now - first >= WORLD_S or self.moving is not None and now - max(first, self.moving) >= SETTLE_S:
            self.hub.frame(index, head, au)
        was = self.sup.state
        self.sup.video()
        if self.sup.state != was:
            self.follow()

    def _ask_key(self, view: View) -> None:
        if not self.leaving:                # the scene before this one is told nothing more, and its frames go nowhere
            self._spawn(self._ask("idr", view=view.index))

    async def _ask(self, op: str, **fields) -> bool:
        """One control request; what the engine says no to is logged and kept for the status."""
        control = self.link.control
        reply = await control.request(op, **fields) if control else {"ok": False, "error": "no engine"}
        what = f"{op} {fields.get('path') or fields.get('screen') or ''}".strip()
        if reply.get("ok"):
            self.problems.pop(what, None)
        else:
            log.warning("%s: %s", what, reply.get("error"))
            self.problems[what] = str(reply.get("error"))
        return bool(reply.get("ok"))

    async def _set_up(self) -> None:
        async with self.syncing:
            control = self.link.control
            if control is None:
                return
            if self.swap is not None:           # the engine was asked for another map: is this link from there?
                at = (await control.request("stats")).get("map")
                if self.link.control is not control or self.swap is None:
                    return
                if at != self.exhibit.map:
                    if control is not self.swap:        # a new link, the wrong place: its own default map, after a load that failed
                        self.swap = None
                        self.problems["map"] = why = f"the engine opened {at}, not {self.exhibit.map}"
                        self.sup.change_failed(why)
                        self.follow()
                    return
                self.swap, self.leaving = None, False
                self.first.clear()
                self.moving = None
                self.open.clear()               # a new level has no view open, whichever of the two links went first
                self.problems.pop("map", None)
            if not self.set_up:
                own = dict(c.split("=", 1) for c in self.opts.cvar)
                for name, value in {**self._render(), **own}.items():
                    await self._ask("cvar", name=name, value=str(value))
                species = await asyncio.to_thread(self.world.species) if self.world else []      # it waits for them to be placed
                await self._ask("species", list=species, timeout=60.0)
                await self._new_day(control)
                self.breeze.new_engine()
                for name, value in self.breeze.step(time.monotonic(), self.day.night, at_once=True).items():
                    await self._ask("cvar", name=name, value=str(value))
                sent: dict = {}
                while late := {p: v for p, (v, _) in self.sets.items() if p not in sent or sent[p] != v}:    # they may change meanwhile
                    for path, value in late.items():
                        await self._ask("set", path=path, value=value, ramp_s=0.0)
                    sent |= late
                if self.link.control is not control:        # the link broke meanwhile: the new one has its own turn
                    return
                self.set_up = True
        self.sup.engine_loaded()
        self.follow()

    async def _new_day(self, control) -> None:
        """The day's light is in proportion to what this engine's level was built with: asked once, before anything is set."""
        if self.day_run == self.link.run:
            return
        built = {}
        for path in self.day.built:
            reply = await control.request("get", path=path)
            if not reply.get("ok") or "value" not in reply:
                log.info("the engine does not say its own %s (%s): taking what is written here", path, reply.get("error"))
                break
            built[path] = reply["value"]
        if self.link.control is not control:
            return
        self.day_run = self.link.run
        for path, value in self.day.sent.items():       # what the day set for the last one; what the API set stays
            if self.sets.get(path, (None,))[0] == value:
                del self.sets[path]
        self.day.engine(built)
        self._follow_day()

    def _follow_day(self) -> None:
        for path, value in self.day.step(time.monotonic(), at_once=not self.set_up).items():
            self.set_path(path, value, RAMP_S)
        if self.world and self.world.night != self.day.night:
            self.world.set_night(self.day.night)

    def _follow_breeze(self) -> None:
        if self.set_up:                     # an engine that is not up yet is told all of it in _set_up
            for name, value in self.breeze.step(time.monotonic(), self.day.night).items():
                self._spawn(self._ask("cvar", name=name, value=str(value)))
        if self.world and abs(self.world.swell - self.breeze.swell) > 0.01:
            self.world.set_swell(round(self.breeze.swell, 3))

    def _follow_settings(self) -> None:
        """Once a tick, not as they come: a slider being dragged says sixty a second."""
        if self.world and self.world_of == self.exhibit.name:
            for name, value in self.settings.items():
                if self.world.settings.get(name) != value:
                    self.world.setting(name, value)

    async def _sync_views(self) -> None:
        """Bring the engine's open views to the screens being watched."""
        async with self.syncing:
            if not self.set_up or not self.link.control:
                return
            size = self.opts.size_shared if self.opts.size_shared and len(self.hub.watched()) > 1 else self.opts.size
            for s in self.open - self.hub.watched() | (self.open if size != self.view_size else set()):
                await self._ask("view_close", view=self.hub.view(s).index)
                self.open.discard(s)
            self.view_size = size
            for s in self._to_open():               # a view that is open already goes on without a break, seen from its new place
                w, h = size
                stand, view = self._strength(), self.hub.view(s)
                hdr, gain = self._hdr(s), self.hub.gain(view)
                if await self._ask("view_open", view=view.index, screen=s, w=w, h=h, fps=self.opts.fps,
                                   resolution=self._resolution(h), bitrate=self._bitrate(hdr),
                                   **self._windows()[s], **({"hdr": True, "gain": gain} if hdr else {}), timeout=60.0):
                    self.open.add(s)
                    self.seen_from[s], self.in_hdr[s] = stand, hdr
                    if hdr and self.hub.gain(view) != gain:         # it was turned meanwhile
                        await self._ask("view_gain", view=view.index, gain=self.hub.gain(view))
                else:
                    self.sync_after = time.monotonic() + VIEW_RETRY_S

    def _render(self) -> dict:
        """The machine's settings with this scene's own over them, and what an earlier scene's record had changed put back."""
        back = {k: v for k, v in config.put_back().items() if k in self.changed}
        self.changed |= set(self.exhibit.render)
        return {**config.quality()[self.opts.quality], **back, **self.exhibit.render}

    def _hdr(self, screen: str) -> bool:
        """Is this screen's view to be drawn in HDR: its viewers take it, and the scene has some."""
        return self.exhibit.hdr and self.hub.hdr(self.hub.view(screen))

    def _bitrate(self, hdr: bool) -> int:
        """Bits a second for a view. One in HDR may go to its TV as it is, so they share what the house's network has room for."""
        if not hdr:
            return round(self.opts.bitrate_mbps * 1e6)
        return round(self.opts.bitrate_hdr_mbps * 1e6 / max(1, sum(self._hdr(s) for s in self.hub.watched())))

    def _resolution(self, h: int) -> float:
        """The share of a view's height that is drawn; the upscaler makes the rest."""
        lines = self.exhibit.lines
        return self.opts.resolution if lines is None else max(0.25, min(1.0, lines / h))

    def _to_open(self) -> set[str]:
        """The watched screens with no view open, or one seen from where nobody stands any more, or in SDR where HDR is wanted, or the other way."""
        stand = self._strength()
        return {s for s in self.hub.watched() if s not in self.open or self.seen_from.get(s) != stand
                or self.in_hdr.get(s, False) != self._hdr(s)}

    def _strength(self, exhibit=None) -> float:
        if self.viewpoint is not None:
            return self.viewpoint
        own = (exhibit or self.exhibit).eye_strength
        return self.opts.eye_strength if own is None else own

    def _windows(self, exhibit=None) -> dict[str, dict]:
        e = exhibit or self.exhibit
        return views.windows(strength=self._strength(e), scale=e.scale, eye_back=e.eye_back, eye_drop=e.eye_drop, around=e.around)

    # -- which scene

    def _its_day(self):
        if self.exhibit.light:
            return load(self.exhibit.light)(smconfig.deployment().location)
        return Day(smconfig.read_data(config.SCENE_DIR / self.exhibit.day), smconfig.deployment().location) if self.exhibit.day else NoDay()

    def _choose(self) -> None:
        """Follow the viewer who asked last, once that has held for a moment."""
        want, now = self.hub.wanted(), time.monotonic()
        if want == self.exhibit.name:
            self.another_since = None
            return
        if self.another_since is None:
            self.another_since = now
        if self.sup.state == CHANGING:          # one change at a time: the next follows when this one has its picture, or has failed
            return
        if self.sup.state == OFF or now - self.another_since >= CHANGE_AFTER_S:
            self._change(want)

    def _change(self, name: str) -> None:
        log.info("the scene changes from %s to %s", self.exhibit.name, name)
        quick = self.set_up and self.link.control is not None and self.link.run != self.cannot_swap
        self.exhibit, self.another_since = config.EXHIBITS[name], None
        quick = quick and self._missing() is None               # what is not there is said by a start, as ever
        self.hub.exhibit = name
        self.leaving, self.set_up = self.proc.alive, False      # the old engine is told nothing more
        self.swap, self.sent_epoch = None, None
        self.sets, self.problems, self.day_run, self.said = {}, {}, None, None
        self.viewpoint = None
        self.day, self.settings = self._its_day(), {}
        mine = [v for view in self.hub.views.values() for v in self.hub.of(view)]
        for viewer in sorted(mine, key=lambda v: v.asked):      # what they asked of it before it was here
            if self.hub.may_ask(viewer):
                self._params(viewer.params)
        self.hub.tell_all(self._elsewhere(), others=True)
        self.sup.change(f"changing to {self.exhibit.label or name}", quick=quick)
        self.sup.set_viewers(self.hub.viewers)

    def _elsewhere(self) -> dict:
        return {"state": "off", "why": f"another screen is showing {self.exhibit.label or self.exhibit.name}"}

    # -- the world

    def _state(self, world: WorldRunner, msg: bytes) -> None:
        """A STATE message, 60 a second. The engine gets its roster first, and again whenever the epoch changes."""
        if world is not self.world or self.leaving or not self.set_up or self.link.state is None:
            return
        epoch = int.from_bytes(msg[P.HEADER_BYTES - 4:P.HEADER_BYTES], "little")
        if epoch != self.sent_epoch:
            e, rows = self.world.roster()
            self.link.state.write(P.pack_roster(np.asarray(rows), epoch=e))
            self.sent_epoch = e
            if e != epoch:
                return
        self.link.send_state(msg)
        if self.moving is None:
            self.moving = time.monotonic()

    def _world_wanted(self, want: bool) -> None:
        if self.world is not None and not (want and self.world_of == self.exhibit.name):
            world, self.world = self.world, None
            self._spawn(asyncio.to_thread(world.stop))
        if want and self.world is None:
            loop, e = asyncio.get_running_loop(), self.exhibit
            self.worlds += 1
            world = self.world = WorldRunner(config.built_scene(), self.opts.seed, list(self._windows().values()), self.day.night,
                                             world=e.world, cast=e.cast, events=e.events, epoch=self.worlds, settings=self.settings)
            self.world_of = e.name
            world.on_state(lambda msg: loop.call_soon_threadsafe(self._state, world, msg))
            world.start()

    async def _ahead(self) -> None:
        """The default scene's world is built while nobody is watching: at a start it takes 40 s on a full PC, and half a second is wanted."""
        if self.world is not None:
            return
        e = config.EXHIBITS[config.DEFAULT]             # whatever was shown last
        for night in sorted((0.0, 1.0), key=lambda n: abs(n - self.day.night)):     # day and night both; dusk and dawn never come twice the same
            made = (e.world, config.built_scene(), self.opts.seed, list(self._windows(e).values()), night)
            if await asyncio.to_thread(saved.lacking, *made):
                break
        else:
            return
        log.info("building the next start's world, %s", "night" if night else "day")
        self.builder = child = await asyncio.create_subprocess_exec("nice", "-n", "10", *saved.command(*made), cwd=saved.REPO, stdin=asyncio.subprocess.DEVNULL)
        await child.wait()
        self.builder = None

    # -- everything that follows from the supervisor's state

    def follow(self) -> None:
        sup = self.sup                      # the world lives on through a crash, so the same animals are there after it
        self._world_wanted(sup.state in (STARTING, LIVE, IDLE, CHANGING) or sup.state == FAILED and sup.wanted and not sup.unavailable)
        if (self.set_up and (self.open != self.hub.watched() or self._to_open()) and not self.syncing.locked()
                and time.monotonic() >= self.sync_after):
            self._spawn(self._sync_views())
        news = self.sup.news()
        said = (news["state"], news["why"]) if news else None
        if said != self.said:
            self.said = said
            if news:
                self.hub.tell_all(news)

    async def run(self, stop: asyncio.Event) -> None:
        next_stats, last = 0.0, time.monotonic()
        next_ahead = last + 5.0
        while not stop.is_set():
            if (held := time.monotonic() - last - TICK_S) > HELD_S:
                log.warning("the loop was held for %.1f s: no picture went out meanwhile", held)
            last = time.monotonic()
            self._choose()
            self.sup.tick()
            self._follow_day()
            self._follow_breeze()
            self._follow_settings()
            self.follow()
            if self.set_up and time.monotonic() >= next_stats:
                next_stats = time.monotonic() + STATS_S
                self._spawn(self._get_stats())
            if self.builder is None and self.opts.engine == "unreal" and time.monotonic() >= next_ahead:
                next_ahead = time.monotonic() + AHEAD_S
                self._spawn(self._ahead())
            with contextlib.suppress(asyncio.TimeoutError):
                await asyncio.wait_for(stop.wait(), TICK_S)
        if self.builder and self.builder.returncode is None:
            self.builder.terminate()
        self.sup.close()
        self._world_wanted(False)
        while self.proc.alive:
            await asyncio.sleep(0.1)
            self.sup.tick()
        await asyncio.gather(*self.tasks, return_exceptions=True)
        await self.link.close()

    async def _get_stats(self) -> None:
        if self.link.control:
            reply = await self.link.control.request("stats")
            if reply.pop("ok", False):
                reply.pop("id", None)
                self.stats = reply

    # -- the viewers and the API

    def set_path(self, path: str, value, ramp_s: float) -> bool:
        """Remembered for every later engine too. True if there is one to tell now."""
        if self.sets.get(path, (None,))[0] == value:
            return self.set_up
        self.sets[path] = (value, ramp_s)
        if self.set_up:
            self._spawn(self._ask("set", path=path, value=value, ramp_s=ramp_s))
        return self.set_up

    async def view(self, request: web.Request) -> web.StreamResponse:
        q = request.query
        exhibit = q.get("exhibit", config.DEFAULT)
        if exhibit not in config.EXHIBITS:
            raise web.HTTPBadRequest(text=f"no exhibit {exhibit!r}: {', '.join(config.EXHIBITS)}\n")
        try:
            asked = _when(q.get("asked", 0))
        except ValueError:
            raise web.HTTPBadRequest(text="asked is a time in seconds\n") from None
        screens = smconfig.live_screens()
        if not screens:
            raise web.HTTPConflict(text="this deployment has no live screen\n")
        # a preview or test under another name looks through the first screen's window: no second picture to draw
        screen = q.get("screen") if q.get("screen") in screens else screens[0]
        ws = web.WebSocketResponse(heartbeat=20, compress=False, max_msg_size=1 << 16)
        await ws.prepare(request)
        view, viewer = self.hub.join(screen, exhibit, asked, q.get("real") == "1")
        self._choose()
        log.info("viewer for %s (%s%s), %s: %d watching", screen, q.get("screen"), "" if viewer.real else ", only looking", exhibit, self.hub.viewers)
        self.sup.set_viewers(self.hub.viewers)
        self.follow()
        if exhibit != self.exhibit.name:
            viewer.tell(self._elsewhere() if self.hub.wanted() != exhibit else
                        {"state": "starting", "why": "another scene is closing", "eta_s": round(self.sup.load_s)})
        elif not viewer.queue:
            viewer.tell(self.sup.news() or {"state": "starting", "why": "waiting for a key frame", "eta_s": 1})
        pump = asyncio.create_task(viewer.pump(ws))
        try:
            async for msg in ws:
                if msg.type == WSMsgType.TEXT:
                    self._viewer_says(view, viewer, msg.data)
        finally:
            pump.cancel()
            self.hub.leave(view, viewer)
            log.info("viewer for %s left: %d watching, it got %d frames, %d dropped", screen, self.hub.viewers, viewer.sent,
                     viewer.dropped)
            self.sup.set_viewers(self.hub.viewers)
            self.follow()
            with contextlib.suppress(asyncio.CancelledError, ConnectionError):
                await pump
        return ws

    def _viewer_says(self, view: View, viewer, text: str) -> None:
        try:
            msg = json.loads(text)
            if msg["op"] == "idr":
                self.hub.want_key(view)
            elif msg["op"] == "asked":              # it asks for its scene again, or (0) no longer uses it
                viewer.asked = _when(msg["at"])
            elif msg["op"] == "hdr":                # it takes HDR pictures from now on, or no longer: the view follows within a tick (follow)
                viewer.hdr = msg["on"] is True
            elif msg["op"] == "gain":               # how bright an HDR picture is to be: SDR ones are dimmed by the viewer
                gain, before = float(msg["at"]), self.hub.gain(view)
                if not math.isfinite(gain):
                    raise ValueError("not a number")
                viewer.gain = min(1.0, max(0.0, gain))
                if (now := self.hub.gain(view)) != before and view.screen in self.open and self.in_hdr.get(view.screen):
                    self._spawn(self._ask("view_gain", view=view.index, gain=now))
            elif msg["op"] == "params":
                viewer.params = msg
                if viewer.exhibit == self.exhibit.name and self.hub.may_ask(viewer):
                    self._params(msg)
        except (ValueError, KeyError, TypeError, AttributeError) as e:
            log.warning("a viewer sent %.200r: %s", text, e)

    def _params(self, msg: dict) -> None:
        if (takes := self.day.takes) in msg:
            try:
                self.day.follow(msg[takes])
            except (ValueError, TypeError) as e:
                log.warning("a viewer asked for %s %.50r: %s", takes, msg[takes], e)
        if "breeze" in msg:
            try:
                self.breeze.follow(msg["breeze"])
            except (ValueError, TypeError) as e:
                log.warning("a viewer asked for a breeze of %.50r: %s", msg["breeze"], e)
        if "viewpoint" in msg:              # the open views follow within a tick (follow)
            try:
                stand = float(msg["viewpoint"])
                if not math.isfinite(stand):
                    raise ValueError("not a number")
                self.viewpoint = min(1.0, max(0.0, stand))
            except (ValueError, TypeError) as e:
                log.warning("a viewer asked to stand at %.50r: %s", msg["viewpoint"], e)
        for name in sorted(set(msg) - {"op", "daylight", "breeze", "viewpoint", takes}):       # the scene's own: its world gets them within a tick (_follow_settings)
            value = msg[name]
            if isinstance(value, (bool, int, str)) or isinstance(value, float) and math.isfinite(value):
                self.settings[name] = value

    def status(self) -> dict:
        now = time.monotonic()
        if not self.looking and (now - self.disk_at > DISK_S or self.disk["of"] != self.exhibit.name):
            self.looking = True
            self._spawn(self._look_again())                     # for the next one who asks
        return {
            "service": "aquarium", "exhibit": self.exhibit.name, "uptime_s": round(now - self.started),
            "engine": {**self.sup.status(), "kind": self.opts.engine, "missing": self.disk["missing"], "run": self.link.run or None,
                       "pid": self.proc.pid, "stats": self.stats or None, "problems": self.problems or None,
                       "log": str(self.proc.log_file)},
            "viewers": self.hub.viewers,
            "views": {v.screen: {"view": v.index, "viewers": len(v.viewers), "open": v.screen in self.open, **(v.hello or {}),
                                 "epoch": v.live.get("epoch"), "live": v.rates(now), "frames": v.frames, "missed": v.missed,
                                 "queued": [x.frames for x in v.viewers], "dropped": [x.dropped for x in v.viewers]}
                      for v in self.hub.views.values()},
            "world": {**self.world.status(), "scene": self.disk["scene"], "reef_missing": self.disk["reef_missing"]} if self.world else None,
            "states_skipped": self.link.states_skipped,
            "day": self.day.status(), "breeze": self.breeze.status(), "viewpoint": self._strength(),
            "settings": self.settings,
            "sets": {k: v for k, (v, _) in self.sets.items()},
            "render": {"size": "x".join(map(str, self.opts.size)), "fps": self.opts.fps, "resolution": self.opts.resolution,
                       "quality": self.opts.quality,
                       "bitrate_mbps": self.opts.bitrate_mbps, "bitrate_hdr_mbps": self.opts.bitrate_hdr_mbps, "idle_s": self.opts.idle_s},
        }


def _when(x) -> float:
    at = float(x)
    if not math.isfinite(at):
        raise ValueError(f"{x!r} is not a time")
    return at


def make_app(svc: Service) -> web.Application:
    async def healthz(_: web.Request) -> web.Response:
        return web.json_response({"ok": True, "engine": svc.sup.state, "viewers": svc.hub.viewers})

    async def status(_: web.Request) -> web.Response:
        return web.json_response(svc.status())

    async def start(_: web.Request) -> web.Response:
        if lacking := await asyncio.to_thread(config.missing, svc.opts, svc.exhibit.name):
            return web.json_response({"ok": False, "error": lacking}, status=409)
        svc.sup.start()
        svc.follow()
        return web.json_response({"ok": True, "engine": svc.sup.state})

    async def stop(_: web.Request) -> web.Response:
        svc.sup.stop()
        svc.follow()
        return web.json_response({"ok": True, "engine": svc.sup.state})

    async def body(request: web.Request) -> dict:
        try:
            b = await request.json()
        except ValueError:
            b = None
        if not isinstance(b, dict):
            raise web.HTTPBadRequest(text="a JSON object is needed\n")
        return b

    async def event(request: web.Request) -> web.Response:
        name = str((await body(request)).get("name"))
        if svc.world is None:
            return web.json_response({"ok": False, "error": "the tank is not running"}, status=409)
        try:
            svc.world.event(name)
        except (ValueError, RuntimeError, OSError) as e:
            return web.json_response({"ok": False, "error": str(e)}, status=400)
        return web.json_response({"ok": True})

    async def set_(request: web.Request) -> web.Response:
        b = await body(request)
        if not isinstance(b.get("path"), str) or not isinstance(b.get("value"), (int, float, list)):
            return web.json_response({"ok": False, "error": "path and value are needed"}, status=400)
        try:
            ramp = float(b.get("ramp_s", 0.0))
        except (TypeError, ValueError):
            return web.json_response({"ok": False, "error": "ramp_s is a number of seconds"}, status=400)
        return web.json_response({"ok": True, "applied": svc.set_path(b["path"], b["value"], ramp)})

    app = web.Application()
    app.router.add_get("/healthz", healthz)
    app.router.add_get("/api/v1/status", status)
    app.router.add_post("/api/v1/engine/start", start)
    app.router.add_post("/api/v1/engine/stop", stop)
    app.router.add_post("/api/v1/event", event)
    app.router.add_post("/api/v1/set", set_)
    app.router.add_get("/v1/view", svc.view)
    return app


async def main(opts) -> None:
    stop = asyncio.Event()
    loop = asyncio.get_running_loop()
    for sig in (signal.SIGTERM, signal.SIGINT):
        loop.add_signal_handler(sig, stop.set)
    svc = Service(opts)
    await svc.link.start(opts.link_host, opts.link_port)
    runner = web.AppRunner(make_app(svc), access_log=None, shutdown_timeout=1.0)
    await runner.setup()
    await web.TCPSite(runner, opts.host, opts.port).start()
    log.info("aquarium on %s:%d, link on %s:%d, engine %s%s", opts.host, opts.port, opts.link_host, opts.link_port, opts.engine,
             f" (cannot start: {lacking})" if (lacking := config.missing(opts)) else "")
    await svc.run(stop)
    await runner.cleanup()
    log.info("stopped")


if __name__ == "__main__":
    import smconfig.devices
    smconfig.devices.real("aquarium")          # it may reach the house (smconfig/devices.py)
    options = config.parse()
    logging.basicConfig(stream=sys.stderr, level=options.log_level, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    asyncio.run(main(options))
