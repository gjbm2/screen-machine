"""The video hub: each view's access units from the engine, to everyone watching that view.

The stream has key frames only on request, and every other frame needs the one before it. So, per viewer:

1. It gets nothing until a key frame, then every frame. The first key frame of a source follows a ``live`` message.
2. A viewer that falls ``MAX_QUEUE`` frames behind loses its whole queue and is back at rule 1. Single frames are never
   dropped. The next key frame is marked DISCONTINUITY if the viewer had frames before.
3. A new source (another connection from the engine, or its epoch changed) puts every viewer back at rule 1. The epoch
   viewers see is the hub's own and only ever rises, across engine restarts too.
4. While any viewer waits, a key frame is asked for: at once when the viewer joins or falls behind, then again each
   ``ASK_AGAIN_S`` until one comes (never within ``ASK_GAP_S`` of the last). One key frame serves everyone. A viewer may also ask for itself, and keeps its frames.
5. Messages keep their order with the frames and are never dropped.
6. A view is drawn in HDR only while everyone who decides for it takes HDR (``hdr``). A viewer that does not is never sent an HDR picture: it waits, and
   is told why.
"""
from __future__ import annotations

import asyncio
import json
import time
from collections import deque
from typing import Callable

from . import protocol as P

MAX_QUEUE = 30
ASK_AGAIN_S = 1.0
ASK_GAP_S = 0.25          # after a key frame came, the soonest another is asked for


class Viewer:
    def __init__(self, exhibit: str = "", asked: float = 0.0, real: bool = False) -> None:
        self.exhibit, self.asked = exhibit, asked       # the scene it wants, and when that was asked for
        self.real = real                # a screen that the renderer is drawing for, not somebody's test or tool
        self.params: dict = {}
        self.hdr, self.gain = False, 1.0                # it takes HDR pictures (it says so itself), and how bright it wants them: 1 is full
        self.panel: dict | None = None                  # text it wants written over its HDR picture (the FPS badge), or none
        self.queue: deque[str | bytes] = deque()
        self.frames = 0                 # of the queue
        self.waiting, self.had_frames = True, False
        self.live: dict | None = None   # the live message it was last told
        self.unfit: int | None = None   # the source it was told it can't have
        self.sent = self.dropped = 0
        self.wake = asyncio.Event()

    def tell(self, msg: dict) -> None:
        self.queue.append(json.dumps(msg))
        self.wake.set()

    def interrupt(self) -> None:
        """Rule 1 again: whatever is queued is of no use without the frames after it."""
        self.dropped += self.frames
        self.queue = deque(x for x in self.queue if isinstance(x, str))
        self.frames, self.waiting = 0, True

    def offer(self, head: P.Header, frame: bytes, live: dict) -> None:
        key = bool(head.flags & P.KEY)
        if self.frames >= MAX_QUEUE:
            self.interrupt()
        if self.waiting:
            if not key:
                self.dropped += 1
                return
            if self.live != live:
                self.live = live
                self.tell(live)
            if self.had_frames:
                frame = P.HEADER.pack(P.MAGIC, P.VERSION, P.VIDEO, head.flags | P.DISCONTINUITY, head.size, head.seq,
                                      head.time, head.index, 0, live["epoch"]) + frame[P.HEADER_BYTES:]
            self.waiting, self.had_frames = False, True
        self.queue.append(frame)
        self.frames += 1
        self.wake.set()

    async def pump(self, ws) -> None:
        """Send the queue to a WebSocket until it closes."""
        while not ws.closed:
            await self.wake.wait()
            self.wake.clear()
            while self.queue:
                item = self.queue.popleft()
                if isinstance(item, str):
                    await ws.send_str(item)
                else:
                    self.frames -= 1
                    self.sent += 1
                    await ws.send_bytes(item)


class View:
    """One screen's window: its number on the link, its viewers and its source."""

    def __init__(self, index: int, screen: str):
        self.index, self.screen = index, screen
        self.viewers: set[Viewer] = set()
        self.hello: dict | None = None          # w, h, fps of the engine's connection
        self.source: object = None
        self.live: dict = {}
        self.asked_at = float("-inf")
        self.frames = self.bytes = self.missed = 0
        self.last_seq = -1
        self.arrivals: deque[tuple[float, int]] = deque(maxlen=120)

    def rates(self, now: float) -> dict:
        got = [(t, n) for t, n in self.arrivals if now - t < 2.0]
        span = got[-1][0] - got[0][0] if len(got) > 1 else 0.0
        return {"fps": round((len(got) - 1) / span, 1) if span else 0.0,
                "mbps": round(sum(n for _, n in got[1:]) * 8 / span / 1e6, 1) if span else 0.0}


class Hub:
    def __init__(self, ask_key: Callable[[View], None], clock: Callable[[], float] = time.monotonic):
        self.ask_key, self.clock = ask_key, clock
        self.views: dict[str, View] = {}
        self.epoch = 0
        self.exhibit = ""                       # the scene being shown: a viewer of another one gets no picture

    def view(self, screen: str) -> View:
        if screen not in self.views:
            self.views[screen] = View(len(self.views), screen)
        return self.views[screen]

    def by_index(self, index: int) -> View | None:
        return next((v for v in self.views.values() if v.index == index), None)

    def watched(self) -> set[str]:
        return {s for s, v in self.views.items() if self.of(v)}

    @property
    def viewers(self) -> int:
        """Of the scene being shown."""
        return sum(len(self.of(v)) for v in self.views.values())

    def _decide(self, view: View) -> list[Viewer]:
        return [v for v in self.of(view) if self.may_ask(v)]

    def hdr(self, view: View) -> bool:
        """Is this view to be drawn in HDR: one that takes only SDR has it in SDR for all."""
        who = self._decide(view)
        return bool(who) and all(v.hdr for v in who)

    def gain(self, view: View) -> float:
        """How bright an HDR view is drawn: an SDR one is dimmed by whoever shows it."""
        return min((v.gain for v in self._decide(view)), default=1.0)

    def panel(self, view: View) -> dict | None:
        """The text to write over an HDR view."""
        return next((v.panel for v in self._decide(view) if v.panel), None)

    def of(self, view: View) -> list[Viewer]:
        return [v for v in view.viewers if v.exhibit == self.exhibit]

    def wanted(self) -> str:
        """The scene last asked for among everyone connected; with nobody there, the one it is."""
        every = [v for view in self.views.values() for v in view.viewers if self.may_ask(v)]
        return max(every, key=lambda v: (v.asked, v.exhibit == self.exhibit)).exhibit if every else self.exhibit

    def may_ask(self, viewer: Viewer) -> bool:
        """While a real screen is in use, everyone else only looks: no test may change the scene, or its light, in front of the people
        watching it (24 Dec: one of ours took the reef away from the owner)."""
        return viewer.real or not any(v.real and v.asked > 0 for view in self.views.values() for v in view.viewers)

    def join(self, screen: str, exhibit: str = "", asked: float = 0.0, real: bool = False) -> tuple[View, Viewer]:
        view, viewer = self.view(screen), Viewer(exhibit, asked, real)
        view.viewers.add(viewer)
        self._ask(view)
        return view, viewer

    def leave(self, view: View, viewer: Viewer) -> None:
        view.viewers.discard(viewer)

    def want_key(self, view: View) -> None:
        self._ask(view)

    def tell_all(self, msg: dict, others: bool = False, screens: set[str] | None = None) -> None:
        """The engine is not live (any more): everyone hears why, and waits for a key frame. ``others``: the viewers of
        another scene than the one shown, instead. ``screens``: only of these."""
        for view in [v for v in self.views.values() if screens is None or v.screen in screens]:
            for v in [v for v in view.viewers if (v.exhibit != self.exhibit) == others]:
                v.interrupt()
                v.live = None
                v.tell(msg)

    def source_up(self, index: int, hello: dict) -> None:
        if view := self.by_index(index):
            view.hello, view.source, view.last_seq = hello, None, -1
            view.asked_at = self.clock()        # a source begins with a key frame: no need to ask yet

    def source_down(self, index: int) -> None:
        if view := self.by_index(index):
            view.hello = None

    def frame(self, index: int, head: P.Header, au: bytes) -> None:
        view, now = self.by_index(index), self.clock()
        if view is None or view.hello is None:
            return
        if view.source != head.epoch:
            view.source, view.last_seq = head.epoch, -1
            self.epoch += 1
            view.live = {"state": "live", "epoch": self.epoch, "codec": "hevc", "pixfmt": "nv12", **view.hello}
            for v in self.of(view):
                v.interrupt()
                v.unfit = None
        if head.flags & P.KEY:
            view.asked_at = min(view.asked_at, now - ASK_AGAIN_S + ASK_GAP_S)
        view.missed += max(0, head.seq - view.last_seq - 1) if view.last_seq >= 0 else 0
        view.last_seq = head.seq
        view.frames, view.bytes = view.frames + 1, view.bytes + len(au)
        view.arrivals.append((now, len(au)))
        out = P.pack_header(P.VIDEO, len(au), flags=head.flags, seq=head.seq, time=head.time, index=index,
                            epoch=view.live["epoch"]) + au
        viewers = self.of(view)
        if view.live["pixfmt"] == "p010":
            for v in [v for v in viewers if not v.hdr]:
                if v.unfit != self.epoch:
                    v.unfit = self.epoch
                    v.interrupt()
                    v.live = None
                    v.tell({"state": "starting", "why": "this screen is being drawn in HDR", "eta_s": 1})
            viewers = [v for v in viewers if v.hdr]
        for v in viewers:
            v.offer(head, out, view.live)
        if any(v.waiting for v in viewers):
            self._ask(view)

    def _ask(self, view: View) -> None:
        now = self.clock()
        if view.hello is not None and now - view.asked_at >= ASK_AGAIN_S:
            view.asked_at = now
            self.ask_key(view)
