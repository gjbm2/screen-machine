"""The link to Unreal (docs/AQUARIUM.md section 3): one listener, three roles, each opened by the engine.

The ``Door`` listens and hands each connection to the ``Link`` of the engine that calls, known by its ``run``. Only engines this
service started are served. Any other one that speaks the protocol is a leftover from an earlier run: its control connection gets a
``quit``, its other connections are closed.
A role that connects again replaces its older connection.
"""
from __future__ import annotations

import asyncio
import itertools
import json
import logging
import socket
import time
from typing import Any, Protocol

from . import protocol as P

log = logging.getLogger("aquarium.link")

HELLO_S = 5.0
STATE_BACKLOG = 256 << 10       # a snapshot is latest-only: skip one rather than queue behind this many unsent bytes


class Handler(Protocol):
    def control_up(self) -> None: ...
    def control_down(self) -> None: ...
    def told(self, msg: dict) -> None: ...
    def state_up(self) -> None: ...
    def video_up(self, view: int, hello: dict) -> None: ...
    def video_down(self, view: int) -> None: ...
    def video(self, view: int, head: P.Header, au: bytes) -> None: ...


REQUEST_IDS = itertools.count(1)        # they run on across links: an answer meant for the last one matches nothing


class Control:
    def __init__(self, writer: asyncio.StreamWriter):
        self.writer, self.waiting = writer, {}

    async def request(self, op: str, timeout: float = 10.0, **fields: Any) -> dict:
        """The engine's reply; {"ok": False, "error": ...} also when it never came."""
        rid, fut = next(REQUEST_IDS), asyncio.get_running_loop().create_future()
        self.waiting[rid] = fut
        try:
            self.writer.write(json.dumps({"id": rid, "op": op, **fields}).encode() + b"\n")
            return await asyncio.wait_for(fut, timeout)
        except asyncio.TimeoutError:
            return {"ok": False, "error": f"no reply in {timeout:.0f} s"}
        except OSError as e:
            return {"ok": False, "error": str(e)}
        finally:
            self.waiting.pop(rid, None)

    def reply(self, msg: dict) -> None:
        fut = self.waiting.get(msg.get("id"))
        if fut and not fut.done():
            fut.set_result(msg)

    def lost(self) -> None:
        for fut in self.waiting.values():
            if not fut.done():
                fut.set_result({"ok": False, "error": "the link was lost"})


class Door:
    def __init__(self):
        self.links: list[Link] = []
        self.stranger_at = float("-inf")            # when an engine of another run last called
        self.open: set[asyncio.StreamWriter] = set()
        self.server: asyncio.Server | None = None

    async def start(self, host: str, port: int) -> None:
        self.server = await asyncio.start_server(self._serve, host, port, limit=4 << 20)

    async def close(self) -> None:
        if self.server:
            self.server.close()
        for w in list(self.open):
            w.close()

    async def _serve(self, r: asyncio.StreamReader, w: asyncio.StreamWriter) -> None:
        self.open.add(w)
        sock = w.get_extra_info("socket")
        sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 4 << 20)
        role = "?"
        try:
            hello = json.loads(await asyncio.wait_for(r.readline(), HELLO_S))
            if not isinstance(hello, dict) or hello.get("v") != P.VERSION:
                raise P.ProtocolError("not our hello")
            role = str(hello.get("role"))
            if role not in ("control", "state", "video"):
                raise P.ProtocolError(f"unknown role {role!r}")
            link = next((x for x in self.links if x.run and x.run == hello.get("run")), None)
            if link is None:
                await self._stranger(role, hello, r, w)
            else:
                await link.serve(role, r, w, hello)
        except (P.ProtocolError, ValueError, KeyError, TypeError, AttributeError) as e:
            log.warning("%s connection dropped: %s", role, e)
        except (OSError, asyncio.IncompleteReadError, asyncio.TimeoutError):
            pass
        finally:
            self.open.discard(w)
            w.close()

    async def _stranger(self, role: str, hello: dict, r: asyncio.StreamReader, w: asyncio.StreamWriter) -> None:
        self.stranger_at = time.monotonic()
        if role == "control":
            log.warning("an engine from another run (%s, pid %s) called: told to quit", hello.get("run"), hello.get("pid"))
            w.write(b'{"id":0,"op":"quit"}\n')
            await w.drain()
            await asyncio.wait_for(r.readline(), 2.0)


class Link:
    """One engine's connections."""

    def __init__(self, handler: Handler, door: Door):
        self.on, self.run, self.door = handler, "", door
        self.control: Control | None = None
        self.state: asyncio.StreamWriter | None = None
        self.videos: dict[int, asyncio.StreamWriter] = {}
        self.states_skipped = 0
        self.open: set[asyncio.StreamWriter] = set()
        door.links.append(self)

    def drop(self) -> None:
        """Forget the engine: its connections close."""
        self.run = ""
        for w in list(self.open):
            w.close()

    def send_state(self, msg: bytes) -> None:
        w = self.state
        if w is None or w.is_closing():
            return
        if w.transport.get_write_buffer_size() > max(STATE_BACKLOG, len(msg)):
            self.states_skipped += 1
        else:
            w.write(msg)

    async def serve(self, role: str, r: asyncio.StreamReader, w: asyncio.StreamWriter, hello: dict) -> None:
        self.open.add(w)
        try:
            await getattr(self, f"_{role}")(r, w, hello)
        finally:
            self.open.discard(w)

    async def _control(self, r: asyncio.StreamReader, w: asyncio.StreamWriter, hello: dict) -> None:
        run, control = self.run, Control(w)
        self.control = control
        self.on.control_up()
        try:
            while line := await r.readline():
                msg = json.loads(line)
                if msg.get("event"):                # not an answer: the engine has something to say
                    self.on.told(msg)
                else:
                    control.reply(msg)
        finally:
            control.lost()
            if self.control is control:
                self.control = None
                if self.run == run:
                    self.on.control_down()

    async def _state(self, r: asyncio.StreamReader, w: asyncio.StreamWriter, hello: dict) -> None:
        self.state = w
        self.on.state_up()
        try:
            await r.read()                          # the engine sends nothing here: this ends when it closes
        finally:
            if self.state is w:
                self.state = None

    async def _video(self, r: asyncio.StreamReader, w: asyncio.StreamWriter, hello: dict) -> None:
        run, view = self.run, int(hello["view"])
        hdr = hello.get("pixfmt") == "p010" and hello.get("matrix") == "bt2020-pq"
        if hello.get("codec") != "hevc" or not (hdr or hello.get("pixfmt") == "nv12"):
            raise P.ProtocolError(f"video in {hello.get('codec')} {hello.get('pixfmt')} {hello.get('matrix')}")
        size = {k: int(hello[k]) for k in ("w", "h", "fps")}
        if hdr:
            size |= {"pixfmt": "p010", "matrix": "bt2020-pq"}
        self.videos[view] = w
        self.on.video_up(view, size)
        try:
            while True:
                head = P.unpack_header(await r.readexactly(P.HEADER_BYTES))
                if head.type != P.VIDEO or head.index != view:
                    raise P.ProtocolError(f"message type {head.type} for view {head.index} on view {view}'s video")
                au = await r.readexactly(head.size)
                if self.run != run or self.videos.get(view) is not w:
                    return
                self.on.video(view, head, au)
        finally:
            if self.videos.get(view) is w:
                del self.videos[view]
                if self.run == run:
                    self.on.video_down(view)
