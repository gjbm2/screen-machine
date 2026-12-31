"""One Unreal: its process, its link and everything it has been told. The service (__main__.py) has one, or one for each graphics card.

    The world, the day, the breeze, the scene and the viewers are the service's own (``house``): there is one of each, however many
    engines draw it. An engine is told all of it when it comes up, and then only what changes.
"""
from __future__ import annotations

import asyncio
import logging
import shutil
import time
import uuid

import numpy as np

import smconfig

from . import config, protocol as P
from .fit import Fit
from .link import Link
from .supervisor import IDLE, LIVE, STARTING, EngineProcess, Supervisor

log = logging.getLogger("aquarium")

VIEW_RETRY_S = 5.0
SETTLE_S = 0.6              # a level's first pictures are coarse blocks while the detail streams in (0.25 to 0.5 s, 24 Dec): not shown
WORLD_S = 60.0              # nor is a scene whose animals are not there yet and whose water stands still; after so long it is, whatever is wrong
MAP_REPLY_S = 5.0           # the engine says yes or no to "map" at once; the map itself comes later, on a new link
LINK_LOST = "the link was lost"     # link.py's answer for a request whose link went first: here, the engine left before its yes arrived
OUT_AFTER = 2               # failures in a row, and another engine draws this one's screens
SLOW_S = 90.0               # nor do they wait longer than this for a start, while another engine has a picture
# MiB on the card of a second engine. On 25 Dec one ran on the P4000 beside the build session, with 500 left: the graphics driver froze on both
# cards and the PC had to be reset. One engine takes 2700 to 3700
NEED_MB, KEEP_MB = 3800, 1000
ROOM_S, AGAIN_S = 4.0, 60.0 # while people watch, it starts when there has been room for so long; and for so long after it had to leave a full card
CARDS_S = 1.0               # between two readings: a level that loads takes a gigabyte a second


async def free_memory() -> dict[int, int]:
    """Graphics card -> MiB free; nothing when the driver does not say so at once."""
    p = None
    try:
        p = await asyncio.create_subprocess_exec(shutil.which("nvidia-smi") or "/usr/lib/wsl/lib/nvidia-smi", "--query-gpu=index,memory.used,memory.total",
                                                 "--format=csv,noheader,nounits", stdin=asyncio.subprocess.DEVNULL, stdout=asyncio.subprocess.PIPE,
                                                 stderr=asyncio.subprocess.DEVNULL)
        out, _ = await asyncio.wait_for(p.communicate(), 3.0)
        return {int(i): int(total) - int(used) for i, used, total in (line.split(",") for line in out.decode().splitlines() if line.strip())}
    except (OSError, ValueError, asyncio.TimeoutError):
        return {}
    finally:
        if p and p.returncode is None:
            p.kill()


class Engine:
    def __init__(self, house, adapter: int | None = None, first: bool = True):
        self.house, self.adapter = house, adapter
        self.second = not first                                 # it runs beside another one, and only where there is room (NEED_MB)
        self.crowded = ""                                       # why it may not, until there is room again (look_at_card), everybody has left or the scene changes
        self.coming = False                                     # there is room again: it starts out of sight, and takes its screens when it is ready
        self.room_at: float | None = None                       # since when there is
        self.room_s = ROOM_S
        self.name = "" if first else f"_{adapter}"              # of its log files: the first one's are named as they always were
        self.link = Link(self, house.door)
        self.proc = EngineProcess(self._command, smconfig.state("logs", f"aquarium_engine{self.name}.log"), on_quit=self._quit,
                                  on_exit=self._exited, on_change=self._swap, priority=house.opts.priority)
        self.sup = Supervisor(self.proc, house.missing, idle_s=house.opts.idle_s, start_s=house.opts.start_s, change_s=house.opts.change_s)
        self.leaving = False                                    # it still shows the scene before this one
        self.swap = None                                        # the control link that was asked to open another map, until that map is up
        self.cannot_swap = ""                                   # the run of an engine that has no such op
        self.first: dict[int, float] = {}                       # view -> when its first frame of this level came (SETTLE_S)
        self.sent_epoch: int | None = None                      # the roster the engine has
        self.moving: float | None = None                        # when this engine got its level's first state: from there things move
        self.view_size = house.opts.size                        # what the open views are drawn at
        self.seen_from: dict[str, float] = {}                   # where the viewers stand, as each open view was last told it
        self.panels: dict[str, dict | None] = {}                # the text it was last given to write over a view
        self.in_hdr: dict[str, bool] = {}                       # and whether it was asked to draw it in HDR
        self.fit = Fit(smconfig.state("aquarium_fit.json"), adapter)        # how much of its views' height it draws itself
        self.shares: dict[str, float] = {}                      # ... as each open view was last told it
        self.day_run: str | None = None                         # the run that the day knows
        self.sea: dict[str, float] = {}                         # the breeze's settings, as it was told them
        self.changed: set[str] = set()                          # settings that a scene's record has changed in it
        self.set_up = False                                     # it has the species and the sets
        self.open: set[str] = set()                             # screens whose view it has open
        self.hellos: dict[int, dict] = {}                       # view -> what its video link said: these pictures are coming
        self.syncing = asyncio.Lock()
        self.sync_after = 0.0                                   # a view was refused: not again before this
        self.stats: dict = {}
        self.problems: dict[str, str] = {}                      # what it refused
        self.said: tuple | None = None

    # -- its process (the supervisor's hands)

    def _command(self):
        run = uuid.uuid4().hex[:12]
        self.link.run, self.open, self.set_up, self.sent_epoch, self.stats, self.problems = run, set(), False, None, {}, {}
        self.leaving, self.swap = False, None
        self.first.clear()
        self.hellos.clear()
        self.moving = None
        return *config.command(self.house.opts, run, self.house.exhibit.name, self.adapter, f"aquarium{self.name}.log"), run

    def _quit(self) -> None:
        if self.link.control:
            self.house.spawn(self.link.control.request("quit", timeout=5))

    def _swap(self) -> None:
        """The supervisor chose the quick way (rule 9): the engine that is running opens the other scene's map."""
        self.swap = self.link.control
        self.house.spawn(self._ask_map(self.swap, self.house.exhibit, self.link.run))

    async def _ask_map(self, control, exhibit, run: str) -> None:
        reply = await control.request("map", map=exhibit.map, timeout=MAP_REPLY_S) if control else {"ok": False, "error": "no engine"}
        why = str(reply.get("error"))
        if reply.get("ok") or why == LINK_LOST or self.swap is not control or exhibit is not self.house.exhibit:
            return                              # it goes: its link drops now and comes back from the new map (_set_up). Or this is no longer the question
        if "no such op" in why:                 # an engine built before the op: not asked again
            self.cannot_swap = run
        else:
            self.problems["map"] = why
        self.swap = None
        self.sup.change_failed(why)
        self.house.follow()

    def _exited(self, how: str) -> None:
        self.link.drop()
        self.set_up = False
        self.sup.exited(how)
        self.house.follow()

    # -- its link

    def control_up(self) -> None:
        self.house.spawn(self._set_up())

    def control_down(self) -> None:
        self.set_up = False                 # a new link starts bare: species, views and settings are all sent again
        self.open.clear()
        self.sync_after = 0.0
        self.sup.link_lost()

    def told(self, msg: dict) -> None:
        """The engine reports a fault of its own; one with a view has closed that view, so it is opened again."""
        log.warning("the engine%s says: %s", self.name, msg.get("error"))
        self.problems["engine"] = str(msg.get("error"))
        view = self.house.hub.by_index(msg["view"]) if "view" in msg else None
        if view:
            self.open.discard(view.screen)
            self.sync_after = time.monotonic() + VIEW_RETRY_S

    def state_up(self) -> None:
        self.sent_epoch = None

    def video_up(self, index: int, hello: dict) -> None:
        log.info("video%s for view %d: %s", self.name, index, hello)
        hello = self.hellos[index] = {**hello, **({} if self.adapter is None else {"card": self.adapter})}     # the renderer's FPS badge names it
        if self.house.draws(self, index):
            self.house.hub.source_up(index, hello)

    def video_down(self, index: int) -> None:
        self.hellos.pop(index, None)
        if self.house.draws(self, index):       # not when another engine has taken the screen over
            self.house.hub.source_down(index)

    def video(self, index: int, head: P.Header, au: bytes) -> None:
        if self.leaving or not self.house.draws(self, index):
            return
        now = time.monotonic()
        first = self.first.setdefault(index, now)
        if now - first >= WORLD_S or self.moving is not None and now - max(first, self.moving) >= SETTLE_S:
            self.house.hub.frame(index, head, au)
        was = self.sup.state
        self.sup.video()
        if self.sup.state != was:
            self.house.follow()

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

    def tell(self, op: str, **fields) -> None:
        self.house.spawn(self._ask(op, **fields))

    def say_panel(self, view) -> None:
        """The text over an HDR view, when it is another one than the engine has."""
        s, panel = view.screen, self.house.hub.panel(view)
        if s in self.open and self.in_hdr.get(s) and self.panels.get(s) is not panel:
            self.panels[s] = panel
            self.tell("view_panel", view=view.index, **(panel or {}))

    async def _set_up(self) -> None:
        house = self.house
        async with self.syncing:
            control = self.link.control
            if control is None:
                return
            if self.swap is not None:           # the engine was asked for another map: is this link from there?
                at = (await control.request("stats")).get("map")
                if self.link.control is not control or self.swap is None:
                    return
                if at != house.exhibit.map:
                    if control is not self.swap:        # a new link, the wrong place: its own default map, after a load that failed
                        self.swap = None
                        self.problems["map"] = why = f"the engine opened {at}, not {house.exhibit.map}"
                        self.sup.change_failed(why)
                        house.follow()
                    return
                self.swap, self.leaving = None, False
                self.first.clear()
                self.moving = None
                self.open.clear()               # a new level has no view open, whichever of the two links went first
                self.problems.pop("map", None)
            if not self.set_up:
                own = dict(c.split("=", 1) for c in house.opts.cvar)
                for name, value in {**self._render(), **own}.items():
                    await self._ask("cvar", name=name, value=str(value))
                species = await asyncio.to_thread(house.world.species) if house.world else []      # it waits for them to be placed
                await self._ask("species", list=species, timeout=60.0)
                await self._new_day(control)
                self.sea = {}
                if not house.others_up(self):           # else the sea is as the other engine has it: the same waves in both
                    house.breeze.new_engine()
                    house.breeze.step(time.monotonic(), house.day.night, at_once=True)
                for name, value in self._new_sea().items():
                    await self._ask("cvar", name=name, value=str(value))
                sent: dict = {}
                while late := {p: v for p, (v, _) in house.sets.items() if p not in sent or sent[p] != v}:    # they may change meanwhile
                    for path, value in late.items():
                        await self._ask("set", path=path, value=value, ramp_s=0.0)
                    sent |= late
                if self.link.control is not control:        # the link broke meanwhile: the new one has its own turn
                    return
                self.set_up = True
        self.sup.engine_loaded()
        house.follow()

    async def _new_day(self, control) -> None:
        """The day's light is in proportion to what this engine's level was built with: asked once, before anything is set. Two engines
        have the same level open, so the second has nothing to add, and the light in the first one's picture stays as it is."""
        house = self.house
        if self.day_run == self.link.run:
            return
        built = {}
        for path in () if house.others_up(self) else house.day.built:
            reply = await control.request("get", path=path)
            if not reply.get("ok") or "value" not in reply:
                log.info("the engine does not say its own %s (%s): taking what is written here", path, reply.get("error"))
                break
            built[path] = reply["value"]
        if self.link.control is not control:
            return
        self.day_run = self.link.run
        if not house.others_up(self):           # it may have come up while this one answered
            house.new_day(built)

    def _new_sea(self) -> dict:
        new = {n: v for n, v in self.house.breeze.sent.items() if self.sea.get(n) != v}
        self.sea |= new
        return new

    def follow_breeze(self) -> None:
        if self.set_up:                     # one that is not up yet is told all of it in _set_up
            for name, value in self._new_sea().items():
                self.tell("cvar", name=name, value=str(value))

    def _render(self) -> dict:
        """The machine's settings with this scene's own over them, and what an earlier scene's record had changed put back."""
        own = self.house.exhibit.render
        back = {k: v for k, v in config.put_back().items() if k in self.changed}
        self.changed |= set(own)
        return {**config.quality()[self.house.opts.quality], **back, **own}

    # -- its views

    async def _sync_views(self) -> None:
        """Bring the open views to the watched screens that this engine draws."""
        house, opts = self.house, self.house.opts
        async with self.syncing:
            if not self.set_up or not self.link.control:
                return
            mine = house.screens(self)
            size = self._size(mine)
            for s in self.open - mine | (self.open if size != self.view_size else set()):
                await self._ask("view_close", view=house.hub.view(s).index)
                self.open.discard(s)
            self.view_size = size
            for s in self._to_open():               # a view that is open already goes on without a break, seen from its new place
                w, h = size
                stand, view = house.strength(), house.hub.view(s)
                hdr, gain, share = house.hdr(s), house.hub.gain(view), self._share()
                if await self._ask("view_open", view=view.index, screen=s, w=w, h=h, fps=opts.fps,
                                   resolution=share, bitrate=house.bitrate(hdr),
                                   **house.windows()[s], **({"hdr": True, "gain": gain, **house.sent(w, h)} if hdr else {}), timeout=60.0):
                    self.open.add(s)
                    self.seen_from[s], self.in_hdr[s], self.shares[s] = stand, hdr, share
                    self.panels.pop(s, None)                         # (a view that was opened anew has none)
                    self.say_panel(view)
                    if hdr and house.hub.gain(view) != gain:         # it was turned meanwhile
                        await self._ask("view_gain", view=view.index, gain=house.hub.gain(view))
                elif not self.leaving:                               # refused; if the scene changed meanwhile the next one asks at once (28 Dec: 5 s lost)
                    self.sync_after = time.monotonic() + VIEW_RETRY_S

    def _to_open(self) -> set[str]:
        """Its watched screens with no view open, or one seen from where nobody stands any more, or in SDR where HDR is wanted, or the other way,
        or drawn larger or smaller than its card can do. Such a view goes on without a break."""
        stand, share, mine = self.house.strength(), self._share(), self.house.screens(self)
        return {s for s in mine if s not in self.open or self._size(mine) != self.view_size or self.seen_from.get(s) != stand
                or self.in_hdr.get(s, False) != self.house.hdr(s) or self.shares.get(s) != share}

    def _large(self) -> str:
        return f"{self.house.exhibit.name} at {self.house.exhibit.size}"

    def _size(self, mine: set[str]) -> tuple[int, int]:
        """What its views are drawn at: the scene's own size, unless this card cannot keep up with that."""
        opts, own = self.house.opts, self.house.exhibit.size
        if opts.size_shared and len(mine) > 1:
            return opts.size_shared
        return own if own and not self.fit.too_big(self._large()) else opts.size

    def _share(self) -> float:
        mine, size = self.house.screens(self), self.view_size
        return self.fit.start(self.house.resolution(size[1]), (self.house.exhibit.name, size, len(mine), any(map(self.house.hdr, mine))),
                              self._large() if size[1] > self.house.opts.size[1] else None)

    # -- the service's rounds

    def look_at_card(self) -> None:
        """Another reading of the cards has come: a second engine leaves its card before that is full, and comes back when there is room, also
        while people watch (the owner, 27 Dec: the other card had all the work until everybody had left)."""
        free = self.house.free.get(self.adapter)
        if not self.second or free is None:
            return
        if self.proc.alive and (self.coming or not self.crowded) and free < KEEP_MB:
            self._crowd(f"only {free} MiB are left on card {self.adapter}")
            self.coming, self.room_at, self.room_s = False, None, AGAIN_S
            self.sup.stop()
            self.house.follow()
        elif self.coming:
            if self.sup.state == IDLE and self.set_up:
                log.info("card %s has room again: it draws its own screens", self.adapter)
                self.coming, self.crowded = False, ""
                self.house.follow()
        elif self.crowded and not self.proc.alive and self.house.hub.viewers:
            now = time.monotonic()
            self.room_at = None if free < NEED_MB + KEEP_MB else self.room_at or now
            if self.room_at and now - self.room_at >= self.room_s:
                self.coming, self.room_at, self.room_s = True, None, ROOM_S
                self.sup.start()

    def _crowd(self, why: str) -> None:
        self.crowded = why
        log.warning("no second engine on card %s: %s", self.adapter, why)

    def _no_room(self) -> bool:
        if not self.second or self.proc.alive:
            return bool(self.crowded)
        free = self.house.free.get(self.adapter)
        if free is not None and free < NEED_MB + KEEP_MB and not self.crowded:
            self._crowd(f"{free} MiB are free on it, and it needs {NEED_MB + KEEP_MB}")
        return free is None or bool(self.crowded)

    def out(self, others: list[Engine]) -> bool:
        """Its screens are better drawn by another one: there is no room on its card, it keeps failing, or its start takes very long while
        another has a picture."""
        return self._no_room() or self.sup.failures >= OUT_AFTER or (self.sup.state == STARTING and self.sup.clock() - self.sup.since > SLOW_S
                                                  and any(e.sup.state == LIVE for e in others))

    def state(self, world, msg: bytes) -> None:
        """A STATE message, 60 a second. The engine gets its roster first, and again whenever the epoch changes."""
        if self.leaving or not self.set_up or self.link.state is None:
            return
        epoch = int.from_bytes(msg[P.HEADER_BYTES - 4:P.HEADER_BYTES], "little")
        if epoch != self.sent_epoch:
            e, rows = world.roster()
            self.link.state.write(P.pack_roster(np.asarray(rows), epoch=e))
            self.sent_epoch = e
            if e != epoch:
                return
        self.link.send_state(msg)
        if self.moving is None:
            self.moving = time.monotonic()

    def can_swap(self) -> bool:
        return self.set_up and self.link.control is not None and self.link.run != self.cannot_swap

    def leave(self) -> None:
        """Another scene is chosen: this engine is told nothing more of the old one."""
        self.leaving, self.set_up = self.proc.alive, False
        self.swap, self.sent_epoch = None, None
        self.problems, self.day_run, self.said, self.crowded = {}, None, None, ""
        self.coming, self.room_at, self.room_s = False, None, ROOM_S

    def follow(self) -> None:
        if (self.set_up and (self.open != self.house.screens(self) or self._to_open()) and not self.syncing.locked()
                and time.monotonic() >= self.sync_after):
            self.house.spawn(self._sync_views())
        news = self.sup.news()
        said = (news["state"], news["why"]) if news else None
        if said != self.said:
            self.said = said
            if news:
                self.house.hub.tell_all(news, screens=self.house.screens(self))

    async def get_stats(self) -> None:
        if self.link.control:
            reply = await self.link.control.request("stats")
            if reply.pop("ok", False):
                reply.pop("id", None)
                self.stats = reply
                if self.sup.state == LIVE and self.open == self.house.screens(self) and not self.leaving and self.fit.look(
                        reply.get("gpu_ms", 0.0), reply.get("fps", 0.0), self.house.opts.fps, time.monotonic()):
                    log.info("engine%s draws %.0f %% of the picture's height now, of %d lines (%.1f ms a frame)", self.name, 100 * self.fit.share,
                             self._size(self.house.screens(self))[1], reply["gpu_ms"])
                    self.follow()

    def status(self) -> dict:
        return {**self.sup.status(), "adapter": self.adapter, "screens": sorted(self.house.screens(self)), "crowded": self.crowded or None,
                "free_mb": self.house.free.get(self.adapter), "run": self.link.run or None,
                "pid": self.proc.pid, "stats": self.stats or None, "resolution": round(self.fit.share, 2), "problems": self.problems or None, "log": str(self.proc.log_file)}
