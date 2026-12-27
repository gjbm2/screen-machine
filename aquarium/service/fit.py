"""How much of a view's height an engine draws itself; the upscaler makes the rest.

It begins at what the scene asks for. A card with time to spare draws more, a step at a time, and gives the last step back when a frame no longer
fits. So each card does what it can: a better one shows a better picture with no setting changed. A card that just misses the frame rate at the
scene's own share draws a little less than it (GIVE), for a picture that hitches is worse than one a tenth softer (26 Dec: open ocean on the P4000).
"""
from __future__ import annotations

STEPS = (0.5, 0.58, 0.67, 0.77, 0.88, 1.0)
GOOD, BAD = 3, 2                    # readings in a row before a step up, and down
FULL = 0.88                         # of a frame's time: a step up may not be expected to need more
FIXED = 0.4                         # of a frame's time does not grow with its pixels (27 Dec, the jellies in 4K on the 4060: 6.1 ms at 0.58 and 9.1 at 1.0,
                                    # so half). Reckoned a little less, so a step that was taken has room left
FIRST_S = 5.0                       # what a scene's first pictures cost says nothing (27 Dec: 25.7 ms, and 11 a moment later)
OVER = 0.98
GIVE = 0.75                         # of the scene's own share: the least a card that is late may go down to
BARRED_S = 600.0                    # a step that turned out too much is left alone this long


class Fit:
    def __init__(self):
        self.least = self.share = 0.0
        self.barred: dict[float, float] = {}
        self.good = self.bad = 0
        self.since: float | None = None     # the first reading
        self.of: object = None

    def start(self, least: float, of: object) -> float:
        """The share to draw at. Another scene, or another number of views (`of`), begins again at the least."""
        if of != self.of or least != self.least:
            self.of, self.least, self.share = of, least, least
            self.barred.clear()
            self.good = self.bad = 0
            self.since = None
        return self.share

    def _down(self) -> float:
        """The next share down, 0 for none."""
        return max([s for s in (*STEPS, self.least) if max(STEPS[0], GIVE * self.least) <= s < self.share - 0.01], default=0.0)

    def look(self, gpu_ms: float, fps: float, want: float, now: float) -> bool:
        """A reading of its figures. True: the share is another one now."""
        if gpu_ms <= 0 or fps <= 0 or want <= 0 or not self.share:
            return False
        self.since = now if self.since is None else self.since
        if now - self.since < FIRST_S:
            return False
        frame = 1000.0 / want
        over = gpu_ms > OVER * frame or fps < 0.93 * want
        up = next((s for s in STEPS if s > self.share + 0.01 and self.barred.get(s, 0.0) <= now), None)
        room = up is not None and not over and gpu_ms * (FIXED + (1 - FIXED) * (up / self.share) ** 2) < FULL * frame
        self.good, self.bad = self.good + 1 if room else 0, self.bad + 1 if over else 0
        if self.good >= GOOD:
            self.share = up
        elif self.bad >= BAD and self._down():
            self.barred[self.share] = now + BARRED_S
            self.share = self._down()
        else:
            return False
        self.good = self.bad = 0
        return True
