"""The aquarium service (docs/AQUARIUM.md): the living tank's world, its Unreal renderer and the video to the screens.

    :8708  link.py        Unreal connects here (state, control, video)
           engine.py      one Unreal: what it has been told, and the screens it draws
    :8707  this file      /healthz, /api/v1/*, and the scene's WebSocket /v1/view

    a screen connects -> supervisor.py starts Unreal and the world -> Unreal connects -> species, roster, sets, view_open
    -> video -> hub.py -> every viewer of that screen. The last viewer leaves -> view_close, and --idle-s later Unreal ends.

    another scene is asked for while Unreal is up -> the world is swapped -> control op "map": Unreal lets go of its links
    and views, opens the other level and connects again -> species, roster, sets, view_open, as after a start. If it says
    no, or shows nothing within --change-s: Unreal is stopped and started on the other map, as before (supervisor.py, rule 9).

One Unreal, or one on each graphics card (--adapter given more than once). There is one world, worked out once, and each engine
gets all of it; a screen is drawn on its own card. An engine that keeps failing, or takes very long to start, leaves its
screens to another one until the scene changes or everybody has left (_drawer). So does a second engine with too little room on
its card (engine.py, NEED_MB): a full card froze the whole PC once.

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

from aiohttp import WSMsgType, web

import smconfig

from . import config, engine as engines, views
from .breeze import Breeze
from .daylight import RAMP_S, Day
from .engine import CARDS_S, Engine
from .fit import COMES_S, GOES_S
from .hub import Hub, View
from .link import Door
from .supervisor import CHANGING, FAILED, IDLE, LIVE, OFF, STARTING
from .world import saved
from .world.runner import WorldRunner, load

log = logging.getLogger("aquarium")

TICK_S = 0.25
STATS_S = 2.0
DISK_S = 10.0                   # how old what the status says of the disk may be
HELD_S = 0.25                   # longer than this between two ticks is said in the log
STRANGER_S = 2.5            # an engine of another run called this recently: let it end before starting ours
CHANGE_AFTER_S = 1.5        # another scene is wanted: for this long, since a mode brings its screens one after another
AHEAD_S = 120.0             # while nobody is watching: is the next start's world still the one that is kept? (world/saved.py)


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
        self.exhibit = config.EXHIBITS[config.DEFAULT]          # the scene being shown, on every screen
        self.hub.exhibit = self.exhibit.name
        self.another_since: float | None = None                 # when a viewer first wanted another one
        self.door = Door()
        self.door.stranger_at = self.started                    # a leftover engine calls within a second or so
        self.engines = [Engine(self, a, first=i == 0) for i, a in enumerate(opts.adapter or [None])]
        on = {e.adapter: e for e in self.engines}
        self.home = {s: on[card] for s, card in config.cards().items() if card in on}      # the engine on each screen's own card
        self.drawn: dict[str, Engine] = {}                      # who draws it now (_share)
        self.free: dict[int, int] = {}                          # MiB free on each card, as last read (_look_at_cards); only with a second engine
        self.world: WorldRunner | None = None
        self.world_of: str | None = None                        # the scene it is the world of
        self.worlds = 0                                         # made so far: each one's roster has the next number
        self.viewpoint: float | None = None                     # where the viewers say they stand (0: in front of each screen, 1: the room's one eye); None: the scene's own
        self.sets: dict[str, tuple] = {}                        # path -> (value, ramp): applied again to every new engine
        self.day = self._its_day()
        self.settings: dict = {}                                # the scene's own, as its viewers set them: for its world
        self.breeze = Breeze()
        self._take_wind()
        self.tasks: set[asyncio.Task] = set()
        self.builder = None                                     # the process that builds the next start's world ahead
        self.tried: set = set()                                 # ... and the files it was started for
        self.began = time.monotonic()
        self.ahead: asyncio.Task | None = None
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

    def spawn(self, coro) -> asyncio.Task:
        t = asyncio.create_task(coro)
        self.tasks.add(t)
        t.add_done_callback(self._done)
        return t

    def _done(self, t: asyncio.Task) -> None:
        self.tasks.discard(t)
        if not t.cancelled() and t.exception():
            log.error("a task failed", exc_info=t.exception())

    # -- the engines

    def missing(self) -> str | None:
        if time.monotonic() - self.door.stranger_at < STRANGER_S:
            return "making sure no earlier engine is still running"
        return config.missing(self.opts, self.exhibit.name)

    @property
    def up(self) -> list[Engine]:
        """The engines that know the scene and are told what changes."""
        return [e for e in self.engines if e.set_up]

    def others_up(self, engine: Engine) -> bool:
        return any(e is not engine for e in self.up)

    @property
    def lead(self) -> Engine:
        """The one that stands for all where only one is asked about: the first that runs."""
        return next((e for e in self.engines if e.sup.state == LIVE), None) or next((e for e in self.engines if e.sup.state != OFF), self.engines[0])

    def screens(self, engine: Engine) -> set[str]:
        """The watched screens that this engine draws."""
        return {s for s in self.hub.watched() if self.drawn.get(s, self.engines[0]) is engine}

    def draws(self, engine: Engine, index: int) -> bool:
        view = self.hub.by_index(index)
        return view is not None and self.drawn.get(view.screen, self.engines[0]) is engine

    def _drawer(self, screen: str) -> Engine:
        """The engine on the screen's own card, unless that one is out and another is not."""
        own = self.home.get(screen, self.engines[0])
        others = [e for e in self.engines if e is not own]
        return next((e for e in others if not e.out([own])), own) if own.out(others) else own

    def _share(self) -> None:
        """Give every watched screen its engine, and every engine the number of its viewers."""
        if len(self.engines) > 1 and not self.hub.viewers:      # nobody there: an engine that was out may try again
            for e in self.engines:
                if not e.sup.wanted:
                    e.sup.forgive()
                    e.crowded = ""
        for s in self.hub.watched():
            engine, before = self._drawer(s), self.drawn.get(s)
            if engine is before:
                continue
            self.drawn[s] = engine
            view = self.hub.view(s)
            if before is None:
                continue
            log.warning("%s is drawn on card %s now, not on card %s", s, engine.adapter, before.adapter)
            self.hub.tell_all({"state": "starting", "why": "another graphics card draws this screen from now on", "eta_s": 3}, screens={s})
            self.hub.source_down(view.index)
            if view.index in engine.hellos:                     # it never stopped drawing it
                self.hub.source_up(view.index, engine.hellos[view.index])
        for e in self.engines:
            n = sum(len(self.hub.of(self.hub.view(s))) for s in self.screens(e))
            if n != e.sup.viewers:
                e.sup.set_viewers(n)

    async def _look_at_cards(self) -> None:
        """While a second engine may run: is there room on its card."""
        while True:
            self.free = await engines.free_memory()
            for e in self.engines:
                e.look_at_card()
            await asyncio.sleep(CARDS_S)

    def _ask_key(self, view: View) -> None:
        engine = self.drawn.get(view.screen, self.engines[0])
        if not engine.leaving:              # the scene before this one is told nothing more, and its frames go nowhere
            engine.tell("idr", view=view.index)

    # -- the light and the sea, the same for every engine

    def new_day(self, built: dict) -> None:
        """The first engine of a scene is up: its level was built with this light."""
        for path, value in self.day.sent.items():       # what the day set for the last one; what the API set stays
            if self.sets.get(path, (None,))[0] == value:
                del self.sets[path]
        self.day.engine(built)
        self._follow_day()

    def _follow_day(self) -> None:
        for path, value in self.day.step(time.monotonic(), at_once=not self.up).items():
            self.set_path(path, value, RAMP_S)
        if self.world and self.world.night != self.day.night:
            self.world.set_night(self.day.night)

    def _follow_breeze(self) -> None:
        if self.up:                         # one that is not up yet is told all of it when it comes up
            self.breeze.step(time.monotonic(), self.day.night)
            for e in self.engines:
                e.follow_breeze()
        if self.world and abs(self.world.swell - self.breeze.swell) > 0.01:
            self.world.set_swell(round(self.breeze.swell, 3))

    def _follow_settings(self) -> None:
        """Once a tick, not as they come: a slider being dragged says sixty a second."""
        if self.world and self.world_of == self.exhibit.name:
            for name, value in self.settings.items():
                if self.world.settings.get(name) != value:
                    self.world.setting(name, value)

    # -- how the views are drawn

    def hdr(self, screen: str) -> bool:
        """Is this screen's view to be drawn in HDR: its viewers take it, and the scene has some."""
        return self.exhibit.hdr and self.hub.hdr(self.hub.view(screen))

    def bitrate(self, hdr: bool) -> int:
        """Bits a second for a view. One in HDR may go to its TV as it is, so they share what the house's network has room for. With an engine
        on each card a view keeps its share while another one opens: a new rate would mean a break in its picture."""
        if not hdr:
            return round(self.opts.bitrate_mbps * 1e6)
        return round(self.opts.bitrate_hdr_mbps * 1e6 / max(len(self.engines), sum(self.hdr(s) for s in self.hub.watched())))

    def sent(self, w: int, h: int) -> dict:
        """How an HDR view is encoded: at the TV's own size when it is drawn smaller, for nothing after the engine makes it sharp."""
        size = self.opts.sent_hdr
        larger = size and size[0] >= w and size[1] >= h and size != (w, h)
        return {**({"sent_w": size[0], "sent_h": size[1]} if larger else {}), **({"preset": self.opts.preset_hdr} if self.opts.preset_hdr != 4 else {})}

    def resolution(self, h: int) -> float:
        """The share of a view's height that is drawn; the upscaler makes the rest."""
        lines = self.exhibit.lines
        return self.opts.resolution if lines is None else max(0.25, min(1.0, lines / h))

    def strength(self, exhibit=None) -> float:
        if self.viewpoint is not None:
            return self.viewpoint
        own = (exhibit or self.exhibit).eye_strength
        return self.opts.eye_strength if own is None else own

    def windows(self, exhibit=None) -> dict[str, dict]:
        e = exhibit or self.exhibit
        return views.windows(strength=self.strength(e), scale=e.scale, eye_back=e.eye_back, eye_drop=e.eye_drop, around=e.around)

    # -- which scene

    def _its_day(self):
        if self.exhibit.light:
            return load(self.exhibit.light)(smconfig.deployment().location)
        return Day(smconfig.read_data(config.SCENE_DIR / self.exhibit.day), smconfig.deployment().location) if self.exhibit.day else NoDay()

    def _take_wind(self) -> None:
        """The scene's own wind, in its day file (`wind`), or the reef's (breeze.py). A wind that cannot be read is said and left out."""
        spec = getattr(self.day, "spec", None)
        try:
            self.breeze.scene(spec.get("wind") if isinstance(spec, dict) else None)
        except (TypeError, ValueError) as e:
            log.warning("%s: its wind cannot be read, the reef's blows instead: %s", self.exhibit.name, e)
            self.breeze.scene(None)

    def _choose(self) -> None:
        """Follow the viewer who asked last, once that has held for a moment."""
        want, now = self.hub.wanted(), time.monotonic()
        if want == self.exhibit.name:
            self.another_since = None
            return
        if self.another_since is None:
            self.another_since = now
        if any(e.sup.state == CHANGING for e in self.engines):          # one change at a time: the next follows when this one has its picture, or has failed
            return
        if all(e.sup.state == OFF for e in self.engines) or now - self.another_since >= CHANGE_AFTER_S:
            self._change(want)

    def _change(self, name: str) -> None:
        log.info("the scene changes from %s to %s", self.exhibit.name, name)
        quick = {e for e in self.engines if e.can_swap()}
        self.exhibit, self.another_since = config.EXHIBITS[name], None
        if self.missing() is not None:                          # what is not there is said by a start, as ever
            quick = set()
        self.hub.exhibit = name
        for e in self.engines:
            e.leave()
        self.sets = {}
        self.viewpoint = None
        self.day, self.settings = self._its_day(), {}
        self._take_wind()
        mine = [v for view in self.hub.views.values() for v in self.hub.of(view)]
        for viewer in sorted(mine, key=lambda v: v.asked):      # what they asked of it before it was here
            if self.hub.may_ask(viewer):
                self._params(viewer.params)
        self.hub.tell_all(self._elsewhere(), others=True)
        for e in self.engines:
            e.sup.change(f"changing to {self.exhibit.label or name}", quick=e in quick)
        self._share()

    def _elsewhere(self) -> dict:
        return {"state": "off", "why": f"another screen is showing {self.exhibit.label or self.exhibit.name}"}

    # -- the world

    def _state(self, world: WorldRunner, msg: bytes) -> None:
        """A step of the world, 60 a second: the same one to every engine."""
        if world is self.world:
            for e in self.engines:
                e.state(world, msg)

    def _world_wanted(self, want: bool) -> None:
        if self.world is not None and not (want and self.world_of == self.exhibit.name):
            world, self.world = self.world, None
            self.spawn(asyncio.to_thread(world.stop))
        if want and self.world is None:
            loop, e = asyncio.get_running_loop(), self.exhibit
            self.worlds += 1
            if self.builder and self.builder.returncode is None:
                self.builder.terminate()                # nothing is built beside a scene that is starting
            world = self.world = WorldRunner(config.built_scene(), self.opts.seed, list(self.windows().values()), self.day.night,
                                             world=e.world, cast=e.cast, events=e.events, epoch=self.worlds, settings=self.settings)
            self.world_of = e.name
            world.on_state(lambda msg: loop.call_soon_threadsafe(self._state, world, msg))
            world.start()

    async def _ahead(self) -> None:
        """Every scene's world is built while nobody is watching, one after another: at a start the reef's takes 40 s on a full PC and the
        penguins' 11, and half a second is wanted."""
        for e in sorted(config.EXHIBITS.values(), key=lambda e: e.name != config.DEFAULT):
            for night in (0.0, 1.0) if e.day or e.light else (0.0,):                # day and night both; dusk and dawn never come twice the same
                if self.world is not None or e.name != config.DEFAULT and time.monotonic() - self.began < AHEAD_S:
                    return                              # (somebody came; or the service has only just started: not beside a start)
                made = (config.built_scene(), self.opts.seed, list(self.windows(e).values()), night)
                file = await asyncio.to_thread(lambda: saved.lacking(e.world, load(e.world), *made))
                if file is None or file in self.tried:
                    continue
                self.tried.add(file)                    # (one that can't be kept is not built again and again)
                log.info("building the next start's world: %s, %s", e.name, "night" if night else "day")
                self.builder = child = await asyncio.create_subprocess_exec("nice", "-n", "10", *saved.command(e.world, *made), cwd=saved.REPO,
                                                                            stdin=asyncio.subprocess.DEVNULL)
                if await child.wait():
                    self.tried.discard(file)            # (stopped, for somebody came)
                    if self.world is None:
                        self.tried.add(file)
                self.builder = None

    # -- everything that follows from the supervisors' states

    def follow(self) -> None:
        self._share()                       # the world lives on through a crash, so the same animals are there after it
        self._world_wanted(any(s.state in (STARTING, LIVE, IDLE, CHANGING) or s.state == FAILED and s.wanted and not s.unavailable
                               for s in (e.sup for e in self.engines)))
        for e in self.engines:
            e.follow()

    async def run(self, stop: asyncio.Event) -> None:
        next_stats, last = 0.0, time.monotonic()
        next_ahead = last + 5.0
        cards = asyncio.create_task(self._look_at_cards()) if len(self.engines) > 1 else None
        while not stop.is_set():
            if (held := time.monotonic() - last - TICK_S) > HELD_S:
                log.warning("the loop was held for %.1f s: no picture went out meanwhile", held)
            last = time.monotonic()
            self._choose()
            for e in self.engines:
                e.sup.tick()
            self._follow_day()
            self._follow_breeze()
            self._follow_settings()
            self.follow()
            if self.up and time.monotonic() >= next_stats:
                next_stats = time.monotonic() + STATS_S
                for e in self.up:
                    self.spawn(e.get_stats())
            if (self.ahead is None or self.ahead.done()) and self.opts.engine == "unreal" and time.monotonic() >= next_ahead:
                next_ahead = time.monotonic() + AHEAD_S
                self.ahead = self.spawn(self._ahead())
            with contextlib.suppress(asyncio.TimeoutError):
                await asyncio.wait_for(stop.wait(), TICK_S)
        if self.builder and self.builder.returncode is None:
            self.builder.terminate()
        if cards:
            cards.cancel()
        for e in self.engines:
            e.sup.close()
        self._world_wanted(False)
        while any(e.proc.alive for e in self.engines):
            await asyncio.sleep(0.1)
            for e in self.engines:
                e.sup.tick()
        await asyncio.gather(*self.tasks, return_exceptions=True)
        await self.door.close()

    # -- the viewers and the API

    def set_path(self, path: str, value, ramp_s: float) -> bool:
        """Remembered for every later engine too. True if there is one to tell now."""
        if self.sets.get(path, (None,))[0] != value:
            self.sets[path] = (value, ramp_s)
            for e in self.up:
                e.tell("set", path=path, value=value, ramp_s=ramp_s)
        return bool(self.up)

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
        ws = web.WebSocketResponse(heartbeat=20, compress=False, max_msg_size=1 << 20)
        await ws.prepare(request)
        view, viewer = self.hub.join(screen, exhibit, asked, q.get("real") == "1")
        self._choose()
        log.info("viewer for %s (%s%s), %s: %d watching", screen, q.get("screen"), "" if viewer.real else ", only looking", exhibit, self.hub.viewers)
        self.follow()
        engine = self.drawn.get(screen, self.engines[0])
        if viewer.real:
            engine.fit.busy(COMES_S, time.monotonic())
        if exhibit != self.exhibit.name:
            viewer.tell(self._elsewhere() if self.hub.wanted() != exhibit else
                        {"state": "starting", "why": "another scene is closing", "eta_s": round(engine.sup.load_s)})
        elif not viewer.queue:
            viewer.tell(engine.sup.news() or {"state": "starting", "why": "waiting for a key frame", "eta_s": 1})
        pump = asyncio.create_task(viewer.pump(ws))
        try:
            async for msg in ws:
                if msg.type == WSMsgType.TEXT:
                    self._viewer_says(view, viewer, msg.data)
        finally:
            pump.cancel()
            self.hub.leave(view, viewer)
            engine = self.drawn.get(screen, self.engines[0])
            engine.say_panel(view)
            if viewer.real:
                engine.fit.busy(GOES_S, time.monotonic())
            log.info("viewer for %s left: %d watching, it got %d frames, %d dropped", screen, self.hub.viewers, viewer.sent,
                     viewer.dropped)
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
                engine = self.drawn.get(view.screen, self.engines[0])
                if (now := self.hub.gain(view)) != before and view.screen in engine.open and engine.in_hdr.get(view.screen):
                    engine.tell("view_gain", view=view.index, gain=now)
            elif msg["op"] == "panel":              # text to write over its HDR picture, or (without data) none
                viewer.panel = {**{k: int(msg[k]) for k in ("x", "y", "w", "h", "serial")}, "data": str(msg["data"])} if msg.get("data") else None
                self.drawn.get(view.screen, self.engines[0]).say_panel(view)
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
            self.spawn(self._look_again())                     # for the next one who asks
        return {
            "service": "aquarium", "exhibit": self.exhibit.name, "uptime_s": round(now - self.started),
            "engine": {**self.lead.status(), "kind": self.opts.engine, "missing": self.disk["missing"]},
            "engines": [e.status() for e in self.engines],
            "viewers": self.hub.viewers,
            "views": {v.screen: {"view": v.index, "viewers": len(v.viewers), "open": v.screen in self.drawn.get(v.screen, self.engines[0]).open, **(v.hello or {}),
                                 "epoch": v.live.get("epoch"), "live": v.rates(now), "frames": v.frames, "missed": v.missed,
                                 "queued": [x.frames for x in v.viewers], "dropped": [x.dropped for x in v.viewers]}
                      for v in self.hub.views.values()},
            "world": {**self.world.status(), "scene": self.disk["scene"], "reef_missing": self.disk["reef_missing"]} if self.world else None,
            "states_skipped": sum(e.link.states_skipped for e in self.engines),
            "day": self.day.status(), "breeze": self.breeze.status(), "viewpoint": self.strength(),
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
        return web.json_response({"ok": True, "engine": svc.lead.sup.state, "viewers": svc.hub.viewers})

    async def status(_: web.Request) -> web.Response:
        return web.json_response(svc.status())

    async def start(_: web.Request) -> web.Response:
        if lacking := await asyncio.to_thread(config.missing, svc.opts, svc.exhibit.name):
            return web.json_response({"ok": False, "error": lacking}, status=409)
        for e in svc.engines:
            e.sup.start()
        svc.follow()
        return web.json_response({"ok": True, "engine": svc.lead.sup.state})

    async def stop(_: web.Request) -> web.Response:
        for e in svc.engines:
            e.sup.stop()
        svc.follow()
        return web.json_response({"ok": True, "engine": svc.lead.sup.state})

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
    if len(svc.engines) > 1:
        svc.free = await engines.free_memory()          # before the first viewer: which card draws its screen hangs on it
    await svc.door.start(opts.link_host, opts.link_port)
    runner = web.AppRunner(make_app(svc), access_log=None, shutdown_timeout=1.0)
    await runner.setup()
    await web.TCPSite(runner, opts.host, opts.port).start()
    log.info("aquarium on %s:%d, link on %s:%d, engine %s on card %s%s", opts.host, opts.port, opts.link_host, opts.link_port, opts.engine,
             ", ".join(str(e.adapter) for e in svc.engines),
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
