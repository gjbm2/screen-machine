"""The TV art page's slow-motion clip loop (src/.../ClipCycle.ts), ported: shared by room_service (the live art feed's
cycle clock and descriptor) and stream_service (the live_art scene, which decodes and plays the clip on its GPU), so
both use exactly the same maths. Pure Python, stdlib only.

One cycle: seek to 0 -> primer at SLOW for PRIMER_S -> ease SLOW..PACE over EASE_IN_S (easeInOutQuad on the rate) ->
cruise at PACE -> ease PACE..SLOW over EASE_OUT_S -> pause on that frame for HOLD_FINAL_S -> the first frame fades
in over it for CROSSFADE_S (the CSS easing) -> RESTART_DELAY_S on the first frame -> the next cycle.
"""

from __future__ import annotations

import math

# ClipCycle.ts constants as exported there (ms -> s).
EASE_IN_S = 2.5              # EASE_IN_DURATION
EASE_OUT_S = 2.5             # EASE_OUT_DURATION
HOLD_FINAL_S = 4.0           # HOLD_FINAL_FRAME
PRIMER_S = 1.5               # PRIMER_PLAYBACK_DURATION
RESTART_DELAY_S = 2.0        # LOOP_RESTART_DELAY
CROSSFADE_S = 8.0            # CROSSFADE_DURATION
FIRST_FRAME_FADE_OUT_S = 0.5  # FIRST_FRAME_FADE_OUT_DURATION: the overlay (frame 0) fades off over the restarted
#                               clip, which is on frame 0 too: no visible change, so not modelled.
PACE = 0.6
SLOW = 0.065
CROSSFADE_EASING = (0.65, 0.0, 0.35, 1.0)   # ArtMedia.tsx OPACITY_EASING, cubic-bezier(0.65, 0, 0.35, 1)


def ease_in_out_quad(p: float) -> float:
    return 2 * p * p if p < 0.5 else 1 - (-2 * p + 2) ** 2 / 2


def ease_area(p: float) -> float:
    """The integral of easeInOutQuad from 0 to p (p in [0, 1]); 0.5 at p = 1."""
    p = min(1.0, max(0.0, p))
    return 2 * p ** 3 / 3 if p < 0.5 else p - 0.5 + 2 * (1 - p) ** 3 / 3


def cubic_bezier(x1: float, y1: float, x2: float, y2: float, x: float) -> float:
    """CSS cubic-bezier(x1, y1, x2, y2) at progress x: the curve's parameter for x by Newton's method (a few steps;
    bisection if it stalls), then its y. Called per render tick during a cross-fade, so kept cheap."""
    if x <= 0:
        return 0.0
    if x >= 1:
        return 1.0
    cx, cy = 3 * x1, 3 * y1
    bx, by = 3 * (x2 - x1) - cx, 3 * (y2 - y1) - cy
    ax, ay = 1 - cx - bx, 1 - cy - by
    s = x
    for _ in range(8):
        e = ((ax * s + bx) * s + cx) * s - x
        if abs(e) < 1e-9:
            break
        d = (3 * ax * s + 2 * bx) * s + cx
        if abs(d) < 1e-6:
            break
        s -= e / d
    else:
        s = -1.0
    if not 0.0 <= s <= 1.0 or abs(((ax * s + bx) * s + cx) * s - x) > 1e-7:
        lo, hi = 0.0, 1.0
        for _ in range(40):
            s = (lo + hi) / 2
            if ((ax * s + bx) * s + cx) * s < x:
                lo = s
            else:
                hi = s
        s = (lo + hi) / 2
    return ((ay * s + by) * s + cy) * s


class ClipTimeline:
    """One cycle of ClipCycle.begin() for a clip of `duration` s, as a function of wall time t in the cycle. The
    <video> stops at its end (no loop attribute), so the media position is clamped to the duration. The seek and rAF
    latencies (tens of ms) are not modelled."""

    def __init__(self, duration: float) -> None:
        d = float(duration)
        if not math.isfinite(d) or d <= 0:
            raise ValueError(f"clip duration {duration!r}")
        self.duration = d
        primer_media = PRIMER_S * SLOW
        ease_in_media = EASE_IN_S * (PACE + SLOW) / 2
        self.cruise_s = max(0.0, d / PACE - (primer_media + ease_in_media) - EASE_OUT_S)
        self.t_ease_in = PRIMER_S
        self.t_cruise = self.t_ease_in + EASE_IN_S
        self.t_ease_out = self.t_cruise + self.cruise_s
        self.t_hold = self.t_ease_out + EASE_OUT_S
        self.t_crossfade = self.t_hold + HOLD_FINAL_S
        self.t_restart = self.t_crossfade + CROSSFADE_S
        self.cycle = self.t_restart + RESTART_DELAY_S

    def _raw(self, t: float) -> float:
        if t <= 0:
            return 0.0
        if t < self.t_ease_in:
            return SLOW * t
        m = SLOW * PRIMER_S
        if t < self.t_cruise:
            u = t - self.t_ease_in
            return m + SLOW * u + (PACE - SLOW) * EASE_IN_S * ease_area(u / EASE_IN_S)
        m += EASE_IN_S * (PACE + SLOW) / 2
        if t < self.t_ease_out:
            return m + PACE * (t - self.t_cruise)
        m += PACE * self.cruise_s
        u = min(t, self.t_hold) - self.t_ease_out
        return m + PACE * u + (SLOW - PACE) * EASE_OUT_S * ease_area(u / EASE_OUT_S)

    def media_time(self, t: float) -> float:
        """The clip's position at cycle time t (wraps at `cycle`)."""
        t = t % self.cycle
        return min(self.duration, self._raw(min(t, self.t_hold)))

    def first_frame_weight(self, t: float) -> float:
        """Opacity of the first-frame overlay at cycle time t (0 outside the cross-fade and the restart delay)."""
        t = t % self.cycle
        if t < self.t_crossfade:
            return 0.0
        if t < self.t_restart:
            return cubic_bezier(*CROSSFADE_EASING, (t - self.t_crossfade) / CROSSFADE_S)
        return 1.0

    def phase_of(self, clip_t: float) -> float:
        """The earliest cycle time at which the clip reaches clip_t (the hold's start when clip_t is past it)."""
        target = min(float(clip_t), self.media_time(self.t_hold))
        if target <= 0:
            return 0.0
        lo, hi = 0.0, self.t_hold
        for _ in range(60):
            mid = (lo + hi) / 2
            if self._raw(mid) < target:
                lo = mid
            else:
                hi = mid
        return hi

    def sample(self, t: float, fps: float, nb_frames: int) -> tuple[int, float]:
        """(frame index, first-frame weight) at cycle time t: what the TV shows. Weight 1 is the first frame itself
        (index 0)."""
        w = self.first_frame_weight(t)
        if w >= 1.0:
            return 0, 1.0
        return frame_index(self.media_time(t), fps, nb_frames), w


def frame_index(media_t: float, fps: float, nb_frames: int) -> int:
    """The frame a <video> shows at media_t (the last one starting at or before it)."""
    return max(0, min(nb_frames - 1, int(math.floor(media_t * fps + 1e-6))))
