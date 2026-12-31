"""A scene's own video, sent on to the players as it came (docs/AQUARIUM.md, "HDR"): which pictures go in which output slot, and
the time each one covers.

The scene goes on running (its playout picks the picture that is due, its decoder decodes), it is only not drawn, so the renderer
can lay something over it, or cut from it, in any slot. A P-frame needs every frame before it, so none is ever left out: a slot
with no new picture sends nothing and the next one covers its time too; a slot with several shares its time between them.
"""
from __future__ import annotations

from collections import deque
from typing import Any, NamedTuple, Optional

LATE = 2            # a key frame up to this many pictures behind the one on screen may still begin the run


class Sample(NamedTuple):
    packet: Any     # aquarium_feed.Packet
    start: int      # ticks
    ticks: int


class Direct:
    def __init__(self, frame_ticks: int) -> None:
        self.frame_ticks = frame_ticks
        self.on = False
        self.run: Optional[int] = None      # the unbroken run of pictures being sent
        self.fmt: Any = None
        self.free = 0                       # the first frame id with no picture on it yet

    def begin(self, queue: deque, shown: int, n: int) -> bool:
        """Start in slot ``n`` if a key frame is due in it (``shown``: the picture on screen until now)."""
        while queue and not (queue[0].key and queue[0].no >= shown - LATE):
            queue.popleft()
        if not queue or queue[0].no > shown + 1:
            return False
        self.on, self.run, self.fmt, self.free = True, queue[0].run, queue[0].fmt, n
        return True

    def whole(self, queue: deque) -> bool:
        """The next picture there is can follow the last one sent. After a gap it can too, for a run begins with a key frame:
        the last picture stays up until that one is due, instead of a turn to SDR and back."""
        if queue and queue[0].key and queue[0].fmt == self.fmt:
            self.run = queue[0].run
        return not queue or (queue[0].run == self.run and queue[0].fmt == self.fmt)

    def slot(self, queue: deque, shown: int, n: int, step: int = 1) -> list[Sample]:
        """The pictures up to ``shown``, over the time from the last one sent to the end of slot ``n``."""
        due = []
        while queue and queue[0].no <= shown and queue[0].run == self.run and queue[0].fmt == self.fmt:
            due.append(queue.popleft())
        if not due:
            return []
        at, end = self.free * self.frame_ticks, (n + step) * self.frame_ticks
        self.free = n + step
        cuts = [at + (end - at) * i // len(due) for i in range(len(due) + 1)]
        return [Sample(p, a, b - a) for p, a, b in zip(due, cuts, cuts[1:])]

    def end(self) -> int:
        """Back to the drawn picture. -> the frame id its first frame has to start from."""
        self.on = False
        return self.free
