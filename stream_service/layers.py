"""The render tree: SourceLayer and TransitionLayer (GPU-agnostic; the buffers come from the frame context).

* ``SourceLayer(source, t0)`` renders a source at local time ``t - t0``.  A scene source with a session
  modulation runs on the scene clock instead: its ``dt`` is scaled by the speed master and ``t_local`` is
  integrated from that (transitions always run in stream seconds).
* ``SourceLayer(source, t0, t0_mono)``: a room's scene (docs/ENSEMBLE.md §8.9, one picture by design): its time runs
  from the room's moment for the cut, ``t0_mono`` (CLOCK_MONOTONIC s on this screen's render clock: the room's photon
  time minus this screen's lead), read from the frame's own time (``FrameCtx.mono``) instead of its frame id, so every
  screen in the room draws the same scene time at the same photon time: a screen that cuts later (a stagger, a slow
  prepare) joins the scene where the room is, a resync never sets it back, and the screens' frame grids don't matter.
  Canon's clock offset (SessionRuntime.clock_off, ensemble.py) runs it that far behind (a round later); before the
  room's moment (the offset past the stagger) it holds its first frame.  It follows a change of the offset only while
  the change keeps the clock running forward at a sane rate (ensemble.CLOCK_SLOW / CLOCK_FAST and the runtime's
  ``clock_off_ok``); a steeper one waits for the next cut.  Without ``t0_mono`` (no room, a person's cue): as above.
* ``TransitionLayer(a, b, transition, n_start)`` renders ``a`` and ``b`` into pooled buffers and blends them.
  Transitions nest: a transition started while another runs takes the running ``TransitionLayer`` as its
  ``a``.  When a transition reaches progress 1 the tree collapses it to its ``b`` (after that frame), and
  everything in ``a`` is closed.
* Events: each transition reports ``started`` on its first rendered frame and ``done`` on the first frame
  that shows ``b`` fully (progress 1), with that frame's pts.  A transition discarded before it finished
  (because an enclosing one completed first) reports ``done`` with ``superseded=True`` at the discarding
  frame, so every ``started`` gets exactly one ``done``.

Timeline: frame ``n`` is at ``t = n / fps`` stream seconds (deterministic; equals the video's mediaTime).

Failure isolation (EFFECTS_LAYER_DESIGN C.1): a plug-in whose ``render`` raises never takes the session down.
A source is replaced by solid black, a transition by a crossfade (for the rest of its duration), an effect by
a passthrough (effects.py).  Each substitution is reported once through ``FrameCtx.report`` (or collected in
``FrameCtx.errors`` when there is no reporter, as in the unit tests).

GPU frame-time guard (guard.py): with ``FrameCtx.timer`` set, every plug-in call (a source, a transition, each
effect) is bracketed by GPU timing events; a plug-in that stays over budget is tripped through ``trip(fc, exc)``:
a source goes black like a failing one (the session cues a recovery), a transition finishes as a cut, an effect
is dropped.  ``StillLayer`` shows a frozen frame (an exit that must not render a slow scene).

Two heavy scenes are never drawn at once (owner, 24 Dec: a crossfade between two fires stuttered): the old one goes
behind a cover and is closed (``BlackoutLayer``), the new one runs unseen until it has loaded and settled, then the cover
goes (``DarkSwitchLayer``).  The cover is black, or the screen's art on a panel that comes down and goes up again (owner,
26 Dec: ``Cover``); going live from the art is its second half, and going back to it the first.  Which scenes are heavy is the session's to say (sessions.py ``_dips``).

Scene frame rate under GPU load (owner, 15 Oct 2026): a scene source whose measured GPU cost per render is over
``RATE_TARGET`` of a frame period renders only every 2nd, 3rd, ... up to 8th frame (``rate_div``) and shows its last frame
in between, so a struggling GPU drops the scene's frame rate (e.g. 15 fps in a 30 fps stream) instead of falling
behind or tripping; transitions, effects and the stream itself still run every frame.  The guard's budget for the
scene scales with ``rate_div``: it trips only a scene that cannot keep up even at ``RATE_MAX_DIV``.  The rate comes
back up once the cost has stayed low enough for ``RATE_UP_S``, or by a try: every ``RATE_PROBE_S`` (doubling while
the tries fail) a slowed scene renders one step faster and stays there unless its cost puts it back.  A drop takes
a smoothed cost over the line, not a pair of slow renders.

The degradation controller (degrade.py, plan change 5) bounds it from below: ``FrameCtx.rate_floor`` (2 = new content
every 2nd slot) is a floor under every scene's own ``rate_div``; the scene's own logic is unchanged.  ``FrameCtx.step``
is the controller's fps step: frame ids stay on the profile's grid (``t = n / fps``) and advance by ``step`` per output
slot, so a rate divider counts output slots (``div * step`` ids) and the scene's budget is the output period.
"""
from __future__ import annotations

import logging
import math
from dataclasses import dataclass, field
from typing import Any, Callable, Iterator, Optional, Protocol

from .easing import ease
from .ensemble import CLOCK_FAST, CLOCK_SLOW

log = logging.getLogger("stream_service.layers")

RATE_TARGET = 0.7      # a scene may cost this share of a frame period per output frame ...
# ... or more when the rest of the frame is not using its part (owner, 23 Dec: the log fire alone at 10.5 ms of a
# 16.7 ms frame on the P4000 was one slow pair of renders from 30 fps, with a third of the frame idle).  What the
# frame's other GPU work (another scene in a crossfade, a transition, effects) leaves of RATE_FRAME, up to RATE_ALONE.
# The two were 0.8 and 0.85 until the evening of 23 Dec (owner: "we should be opportunistic about frame rate.  Anything
# that limits it is probably the wrong engineering approach"): work that fits its frame is drawn every frame, and what
# in fact makes the stream late is degrade.py's to see.
RATE_ALONE = 0.92      # the most a scene may cost, alone in its frame
RATE_FRAME = 0.95      # the whole frame's GPU work
RATE_FIT = 0.8         # what a scene that fits itself is told to aim at (allow_ms): under the line, not on it
RATE_MAX_DIV = 8       # render at most this many frames apart (3.75 fps in a 30 fps stream): degrade, never refuse
# A scene is slowed when its cost has stayed over the line for RATE_DOWN_S, or at once when it is far over it
# (the last pair's lesser render RATE_FAR x the line).  It was slowed the moment the smoothed cost touched the line: the log fire at 180 physics
# steps, ~1.5 ms under it, met a few dear renders (a log carried on, its picture traced behind) and was shown at
# 30 fps for the 10 s until the try, twice in 9 minutes on the great hall (23 Dec, night).  A second of a scene a
# little over its share costs the stream nothing it can't carry (RATE_FRAME is not the whole frame).
RATE_DOWN_S = 1.0
RATE_FAR = 1.4
RATE_UP_S = 3.0        # stream seconds the cost must stay low (with a 20% margin) before the rate comes back up
RATE_EMA = 0.3
RATE_SAMPLES = 24           # a scene's cost is the lower quartile of its last so many renders: a busy computer's
#                             stalls between the scene's launches only ever add to a span, and slowing the scene does
#                             not cure them (24 Dec: a bonfire of 12 ms of GPU work was held at 30, then 15 fps, for
#                             the one render in twenty that read 20 ms with the processor at 100%)
# A slowed scene tries one step faster by itself (owner, 22 Dec: "if 2 frames fail then it sticks at 30 seems idiotic").
# The cost that brings a rate back (RATE_UP_S) is measured at the slower rate, and a scene that steps its own
# physics covers twice the time in each render there: its cost goes up, not down, and it never came back.
RATE_PROBE_S = 5.0         # stream seconds at a slower rate before it tries the next faster one ...
RATE_PROBE_MAX_S = 160.0   # ... and twice as long after each try that fails, up to this
RATE_PROBE_OK_S = 5.0      # a try that lasts this long has worked
RATE_PROBE_SKIP = 3        # samples left out after a try: they were measured at the slower rate
RATE_HOLD_FRAMES = 2   # pooled frames held at once: a transition's outgoing and incoming scenes (the engine reserves)

# notify(kind, phase, pts, tid, superseded)
Notify = Callable[[str, str, float, int, bool], None]


class Pool(Protocol):
    def acquire(self) -> Any: ...
    def release(self, buf: Any) -> None: ...


class FrameOps:
    """Frame primitives the layer tree needs for substitutions and effect mixing.  These defaults work on NumPy
    arrays (unit tests); the engine passes ``gpu.GpuOps`` (CuPy copies and the core kernels)."""

    def copy(self, src: Any, out: Any) -> None:
        out[...] = src

    def fill(self, out: Any, rgb: tuple[int, int, int]) -> None:
        out[..., :3] = rgb
        out[..., 3] = 255

    def crossfade(self, a: Any, b: Any, out: Any, p: float) -> None:
        out[...] = a + (b - a) * p


@dataclass
class FrameCtx:
    n: int          # frame id
    fps: int
    pool: Pool
    retire: Callable[[Any], None] = lambda obj: obj.close()   # how to dispose of a closed source/transition
    ops: FrameOps = field(default_factory=FrameOps)
    # report(kind, obj, exc, action): a plug-in failed and was substituted; None -> appended to ``errors``
    report: Optional[Callable[[str, Any, BaseException, str], None]] = None
    errors: list = field(default_factory=list)
    timer: Any = None       # guard.GpuTimer (engine) or None: begin(owner, kind, obj) -> token, end(token)
    name: str = ""          # the session (logs)
    # this frame's scene sources (the engine resets them per frame): rendered, held (rate_div) and the largest div
    drawn: int = 0
    held: int = 0
    same: int = 0           # drawn, but with no new picture to draw (a scene fed from outside says so: source.fresh)
    div: int = 1
    step: int = 1           # frame ids per output slot (2: the degradation controller's fps step, 60 -> 30)
    rate_floor: int = 1     # the degradation controller's floor under every scene's rate_div (2: every 2nd slot)
    unseen: bool = False    # this render is not shown (DarkSwitchLayer, settling): its cost is not judged
    through: Any = None     # the scene (layer) a cover was drawn over in this frame, its share of each pixel in the alpha (scene_alpha)
    mono: Optional[float] = None   # this frame's time on CLOCK_MONOTONIC (s; the engine's frame_mono): room clocks

    @property
    def t(self) -> float:
        return self.n / self.fps

    def failed(self, kind: str, obj: Any, exc: BaseException, action: str) -> None:
        if self.report is not None:
            try:
                self.report(kind, obj, exc, action)
                return
            except Exception:   # reporting must never fail a frame
                pass
        self.errors.append((kind, obj, exc, action))


class Layer:
    def render(self, fc: FrameCtx, out: Any) -> None:
        raise NotImplementedError

    def collapse(self, fc: FrameCtx) -> "Layer":
        return self

    def close(self, fc: FrameCtx) -> None:
        raise NotImplementedError

    def walk(self) -> Iterator["Layer"]:
        yield self

    def describe(self) -> Any:
        raise NotImplementedError


class SourceLayer(Layer):
    def __init__(self, source: Any, t0: float, t0_mono: Optional[float] = None):
        self.source = source
        self.t0 = t0
        self.t0_mono = t0_mono                      # the room's scene clock (module doc); None: stream time
        self.off: Optional[float] = None            # ... its clock offset in effect (s), from its first frame
        self.off_held = False                       # an offset change it could not glide: kept until the next cut
        self._off_t: Optional[float] = None
        self.last_t: Optional[float] = None
        self.scene_t = 0.0
        self.failed = False
        self.slow = False
        # -- the scene's frame rate under GPU load: render every rate_div-th frame, hold the last in between --
        self.rate_div = 1
        self.hold: Any = None
        self.n_rendered: Optional[int] = None
        self.cost_ema: Optional[float] = None
        self._costs: list = []                      # the last RATE_SAMPLES renders' costs
        self._samples_seen = 0
        self._low_since: Optional[float] = None
        self.div_now = 1                            # what it renders at: rate_div or the controller's floor

    # (the try's state: on the class, so a layer made without __init__ has it)
    _skip = 0                                   # samples still to leave out after a try
    _held_since: Optional[float] = None         # when it was last slowed, or last tried
    _probe_at: Optional[float] = None           # when the try now on trial began
    _probe_wait = RATE_PROBE_S
    _over_since: Optional[float] = None         # since when its cost has been over the line
    _others: Optional[float] = None             # the rest of the frame's GPU work, ms (smoothed)

    def _adapt_rate(self, fc: FrameCtx) -> None:
        """Pick rate_div from this scene's real cost (gpu_stat, read a frame or two late): the larger of its render
        call's own CPU on the host and its GPU span when that outlasted the host's submit (guard: gpu_bound_ms).  A
        span no longer than the submit is the GPU waiting on the host's lock and run-queue stalls, which a slower
        scene rate does not fix (docs/perf/DIAGNOSIS_2026-10-18.md §3: 513 rate changes in 25 min)."""
        st = getattr(self, "gpu_stat", None)
        if st is None or st.samples == self._samples_seen:
            return
        self._samples_seen = st.samples
        if getattr(self.source, "long_frames", 0) > 0 or getattr(self.source, "fitting", False) \
                or getattr(fc, "unseen", False):
            # the scene said it is making itself again (a change of fireplace: one long frame, then some dear
            # ones while its picture is traced; guard.py takes the long one): none of that is its running cost.
            # 23 Dec: each change of the fire's zoom left the scene at 20 fps and the stream at 30.
            # (or it is measuring itself: log_fire's first renders at a rate above the one it will keep, to learn
            # what a physics step costs on this card; 23 Dec, night: they put a fresh fire at 30 fps for 10 s)
            self._costs = []
            return
        if self._skip > 0:
            self._skip -= 1
            return
        cost = max(float(getattr(st, "cpu_ms", 0.0) or 0.0), float(getattr(st, "gpu_bound_ms", 0.0) or 0.0))
        self._costs = [*self._costs[-(RATE_SAMPLES - 1):], cost]
        if len(self._costs) < RATE_SAMPLES // 2:    # a scene's or a try's first few cannot be told from a held-up PC
            return
        ms = sorted(self._costs)[(len(self._costs) - 1) // 4]
        # the lower quartile of the last renders smoothed: a scene is slowed when
        # its cost stays over the line, not by some slow renders (it was up at once)
        self.cost_ema = ms if self.cost_ema is None else self.cost_ema + RATE_EMA * (ms - self.cost_ema)
        period = 1000.0 * max(1, getattr(fc, "step", 1)) / fc.fps               # an output slot
        per = RATE_TARGET * period
        tot = getattr(st, "frame_total", None)      # all the GPU work of the frame this render was in ...
        if tot is not None:
            # ... less this render's own span in it: the rest of that frame.  (It was the smoothed total less
            # the smoothed cost: two measures that move at different times, so the allowance jumped when the
            # scene's own rate or cost changed, 23 Dec.)
            oth = max(float(tot) - float(getattr(st, "last_ms", 0.0) or 0.0), 0.0)
            self._others = oth if self._others is None else self._others + RATE_EMA * (oth - self._others)
            per = min(max(RATE_FRAME * period - self._others, per), RATE_ALONE * period)
        try:                                        # the scene may fit itself to these (log_fire: its physics steps)
            # (of the stream's full-rate frame, whatever it is shown at now: told of the double period at 30 fps, the
            # log fire filled it with physics steps and could not get back to 60; 24 Dec)
            self.source.allow_ms, self.source.cost_ms = min(per, RATE_FIT * 1000.0 / fc.fps), self.cost_ema
        except Exception:
            pass
        want = min(RATE_MAX_DIV, max(1, math.ceil(self.cost_ema / per)))
        if want > self.rate_div and self._probe_at is None and ms < RATE_FAR * per * self.rate_div:
            # (over the line, not far over: slowed only if it stays there; a failing try goes back at once)
            if self._over_since is None:
                self._over_since = fc.t
            if fc.t - self._over_since < RATE_DOWN_S:
                want = self.rate_div
        else:
            self._over_since = None
        if want > self.rate_div:
            self._over_since = None
            if self._probe_at is not None and fc.t - self._probe_at < RATE_PROBE_OK_S:
                self._probe_wait = min(2.0 * self._probe_wait, RATE_PROBE_MAX_S)    # the try failed: wait longer
            self._probe_at, self._held_since = None, fc.t
            self._set_rate(want, fc)
            return
        if self._probe_at is not None and fc.t - self._probe_at >= RATE_PROBE_OK_S:
            self._probe_at, self._probe_wait = None, RATE_PROBE_S                  # the try worked
        if max(1, math.ceil(self.cost_ema / (0.8 * per))) < self.rate_div:
            if self._low_since is None:
                self._low_since = fc.t
            elif fc.t - self._low_since >= RATE_UP_S:
                self._set_rate(max(1, math.ceil(self.cost_ema / (0.8 * per))), fc)
                self._held_since = fc.t
        else:
            self._low_since = None
            if self.rate_div > 1:
                if self._held_since is None:
                    self._held_since = fc.t
                elif fc.t - self._held_since >= self._probe_wait:
                    # the try: one step faster, judged on renders made at that rate alone
                    self._set_rate(self.rate_div - 1, fc, why="trying a faster rate")
                    self._probe_at = self._held_since = fc.t
                    self.cost_ema, self._costs = None, []
                    self._skip = RATE_PROBE_SKIP

    def _set_rate(self, div: int, fc: FrameCtx, why: str = "") -> None:
        log.info("[%s] scene %s: %.1f ms per render (own CPU or real GPU): renders every %s (%.1f fps)%s",
                 getattr(fc, "name", "") or "-", getattr(self.source, "name", type(self.source).__name__),
                 self.cost_ema or 0.0, "frame" if div == 1 else f"{div} frames",
                 fc.fps / max(1, getattr(fc, "step", 1)) / div, f" ({why})" if why else "")
        self.rate_div, self._low_since = div, None

    def render(self, fc: FrameCtx, out: Any) -> None:
        if not self.failed:
            self._adapt_rate(fc)
        div = self.rate_div
        floor = getattr(fc, "rate_floor", 1)
        if floor > div and not getattr(self.source, "internal", False):
            div = floor                                     # the degradation controller's floor (degrade.py)
        self.div_now = div
        if not self.failed and div > 1 and self.hold is not None and self.n_rendered is not None \
                and 0 <= fc.n - self.n_rendered < div * max(1, getattr(fc, "step", 1)):
            fc.ops.copy(self.hold, out)                     # between renders: the last frame again (dt accrues)
            fc.held += 1
            fc.div = max(fc.div, div)
            return
        t_local, dt = self._times(fc)
        if self.failed:
            fc.ops.fill(out, (0, 0, 0))
            return
        if div > 1 and self.hold is None:
            self.hold = fc.pool.acquire()
        elif div == 1 and self.hold is not None:
            fc.pool.release(self.hold)
            self.hold = None
        dst = out if self.hold is None else self.hold
        tok = fc.timer.begin(self, "source", self.source) if fc.timer is not None else None
        try:
            self.source.render(t_local, dt, dst)
        except Exception as e:      # C.1: a failing scene shows black; the session cues a recovery
            self.failed = True
            fc.ops.fill(out, (0, 0, 0))
            fc.failed("source", self.source, e, "solid")
            return
        finally:
            if tok is not None:
                fc.timer.end(tok)
        self.n_rendered = fc.n
        fc.drawn += 1
        if not getattr(self.source, "fresh", True):
            fc.same += 1
        fc.div = max(fc.div, div)
        if dst is not out:
            fc.ops.copy(dst, out)

    def _times(self, fc: FrameCtx) -> tuple[float, float]:
        """(t_local, dt) of the scene at this frame: its clock moves on."""
        mod = getattr(self.source, "modulation", None)
        mono = getattr(fc, "mono", None)
        if self.t0_mono is not None and mono is not None:
            return self._room_clock(mono, mod)
        t_local = fc.t - self.t0
        dt = 0.0 if self.last_t is None else max(0.0, t_local - self.last_t)
        self.last_t = t_local
        if mod is not None:
            dt = mod.scale_dt(dt)
            self.scene_t += dt
            t_local = self.scene_t
        return t_local, dt

    def advance(self, fc: FrameCtx) -> int:
        """This frame of a scene whose own video is being sent on (direct.py): everything but the drawing. -> the number
        of the picture that is due."""
        self.n_rendered = fc.n
        return self.source.advance(self._times(fc)[1])

    def _room_clock(self, mono: float, mod: Any) -> tuple[float, float]:
        """(t_local, dt) on the room's scene clock at this frame (``mono``): the time since the room's moment, back by
        the clock offset, never backwards; a scene source's on its scene clock (x the speed master and motion), from
        where the room is when it joins late."""
        raw = mono - self.t0_mono - self._offset(mono, getattr(mod, "runtime", None))
        if self.last_t is None:                     # its first frame: the room's scene time so far, not 0
            lead_in, dt = max(0.0, raw), 0.0
            self.last_t = lead_in
        else:
            lead_in, dt = 0.0, max(0.0, raw - self.last_t)
            self.last_t = max(self.last_t, raw)
        if mod is None:
            return self.last_t, dt
        if lead_in > 0.0:
            self.scene_t += mod.scale_dt(lead_in)
        dt = mod.scale_dt(dt)
        self.scene_t += dt
        return self.scene_t, dt

    def _offset(self, mono: float, rt: Any) -> float:
        """The clock offset this frame (s): the runtime's (canon; 0 in unison), taken whole on the first frame, then
        followed while each step keeps the clock running forward at a sane rate and the runtime says its glide can be
        followed; else held (to the next cut: a new layer takes the offset then)."""
        try:
            want = float(getattr(rt, "clock_off", 0.0) or 0.0) if rt is not None else 0.0
            ok = bool(getattr(rt, "clock_off_ok", True)) if rt is not None else True
        except (TypeError, ValueError):
            want, ok = 0.0, True
        if self.off is None:
            self.off, self._off_t = want, mono
            return want
        adv = max(0.0, mono - (self._off_t if self._off_t is not None else mono))
        self._off_t = mono
        d = want - self.off
        if d != 0.0 and not self.off_held:
            if ok and -CLOCK_FAST * adv - 1e-9 <= d <= CLOCK_SLOW * adv + 1e-9:
                self.off = want
            else:
                self.off_held = True
        return self.off

    def trip(self, fc: FrameCtx, exc: BaseException) -> None:
        """Over its GPU budget (guard.py): black from the next frame, like a failing scene."""
        if self.failed:
            return
        self.failed = self.slow = True
        fc.failed("source", self.source, exc, "solid")

    def close(self, fc: FrameCtx) -> None:
        if self.hold is not None:
            fc.pool.release(self.hold)
            self.hold = None
        fc.retire(self.source)

    def describe(self) -> Any:
        return getattr(self.source, "name", type(self.source).__name__)


class TransitionLayer(Layer):
    _EPS = 1e-9

    def __init__(self, a: Layer, b: Layer, transition: Any, n_start: int, *, kind: str, tid: int,
                 notify: Notify):
        self.a, self.b = a, b
        self.transition = transition
        self.n_start = n_start
        self.kind, self.tid = kind, tid
        self.notify = notify
        self.started = False
        self.done = False
        self.done_pts: Optional[float] = None
        self.failed = False
        self.slow = False           # tripped by the GPU guard: finished as a cut

    def progress(self, fc: FrameCtx) -> float:
        if self.slow:
            return 1.0
        frames = float(self.transition.duration_s) * fc.fps
        if frames <= 0:
            return 1.0
        p = (fc.n - self.n_start) / frames
        if p <= 0.0:
            return 0.0
        return 1.0 if p >= 1.0 - self._EPS else p   # tolerance for durations that are not whole frames

    def render(self, fc: FrameCtx, out: Any) -> None:
        p = self.progress(fc)
        if not self.started:
            self.started = True
            self.notify(self.kind, "started", fc.t, self.tid, False)
        if p >= 1.0:
            self.b.render(fc, out)
            if not self.done:
                self.done = True
                self.done_pts = fc.t
                self.notify(self.kind, "done", fc.t, self.tid, False)
            return
        need_a, need_b = self.needs(p)
        if need_a and not need_b:
            self.a.render(fc, out)
            return
        if need_b and not need_a:
            self.b.render(fc, out)
            return
        buf_a, buf_b = fc.pool.acquire(), fc.pool.acquire()
        try:
            self.a.render(fc, buf_a)
            self.b.render(fc, buf_b)
            pe = ease(self.transition.easing, p)
            if self.failed:
                fc.ops.crossfade(buf_a, buf_b, out, pe)
            else:
                tok = fc.timer.begin(self, "transition", self.transition) if fc.timer is not None else None
                try:
                    if self.kind == "out" and getattr(self.transition, "covers", False):
                        self.transition.render(1.0 - pe, buf_b, buf_a, out)      # the picture comes back over the scene
                    else:
                        self.transition.render(pe, buf_a, buf_b, out)
                    if getattr(self.transition, "scene_alpha", False):
                        fc.through = self.a if self.kind == "out" else self.b
                except Exception as e:     # C.1: a failing transition becomes a crossfade
                    self.failed = True
                    fc.ops.crossfade(buf_a, buf_b, out, pe)
                    fc.failed("transition", self.transition, e, "crossfade")
                finally:
                    if tok is not None:
                        fc.timer.end(tok)
        finally:
            # all GPU work is on one stream, so a buffer reused later this frame is stream-ordered
            fc.pool.release(buf_a)
            fc.pool.release(buf_b)

    def trip(self, fc: FrameCtx, exc: BaseException) -> None:
        """Over its GPU budget (guard.py): the next frame shows b fully (the transition finishes as a cut)."""
        if self.slow:
            return
        self.slow = True            # (already done: nothing to cut, but the plug-in is reported slow)
        fc.failed("transition", self.transition, exc, "cut")

    def needs(self, p: float) -> tuple[bool, bool]:
        if self.failed:
            return (True, p > 0.0)
        fn = getattr(self.transition, "needs", None)
        if fn is not None:
            return fn(p)
        if getattr(self.transition, "pure_endpoints", True) and p <= 0.0:
            return True, False
        return True, True

    def collapse(self, fc: FrameCtx) -> Layer:
        if self.done:
            self.a.close(fc)
            fc.retire(self.transition)
            return self.b.collapse(fc)
        self.a = self.a.collapse(fc)
        self.b = self.b.collapse(fc)
        return self

    def close(self, fc: FrameCtx) -> None:
        if not self.started:
            self.started = True
            self.notify(self.kind, "started", fc.t, self.tid, False)
        if not self.done:
            self.done = True
            self.notify(self.kind, "done", fc.t, self.tid, True)
        self.a.close(fc)
        self.b.close(fc)
        fc.retire(self.transition)

    def walk(self) -> Iterator[Layer]:
        yield self
        yield from self.a.walk()
        yield from self.b.walk()

    def describe(self) -> Any:
        return {"transition": getattr(self.transition, "name", "?"), "kind": self.kind, "tid": self.tid,
                "a": self.a.describe(), "b": self.b.describe()}


DIP_OUT_S = 0.6             # the old scene's fade to black
DIP_UP_S = 1.2              # the new scene's fade up
DIP_SETTLE_S = (0.25, 1.5)  # the new scene runs unseen at least / at most this long before it fades up
LOAD_HOLD_S = 90.0          # ... after it has loaded, for at most this long: then it shows its own loading state
COVER_DOWN, COVER_UP = 0.6, 0.7      # between two scenes a cover is quick: these shares of its transition's duration


class Black:
    """What stands before a scene while the next one is made ready behind it: black, and a fade there and back."""
    down_s, up_s = DIP_OUT_S, DIP_UP_S

    def draw(self, fc: FrameCtx, scene: Optional[Layer], out: Any, p: float) -> None:
        """``p``: 0 = all cover, 1 = all scene."""
        if scene is None or p <= 0.0:
            fc.ops.fill(out, (0, 0, 0))
        else:
            _from_black(fc, scene, out, p)

    def moves(self, fc: FrameCtx, way: str) -> None:
        """It begins to come "down" over a scene or go "up" from it on this frame."""

    def close(self, fc: FrameCtx) -> None:
        pass


class Cover(Black):
    """The same with a picture in place of black (the screen's art) and a transition that ``covers`` (plugins/base.py): played
    forwards it takes the picture away from the scene, backwards it puts it there."""

    def __init__(self, picture: Layer, transition: Any, down: float = 1.0, up: float = 1.0, own: bool = True,
                 say: Optional[Callable[[str, float, float, Any], None]] = None):
        self.picture, self.transition, self.own = picture, transition, own
        self.say = say                      # (way, pts, seconds, transition): told as it begins to move
        self.down_s, self.up_s = down * float(transition.duration_s), up * float(transition.duration_s)
        self.failed = False

    def moves(self, fc: FrameCtx, way: str) -> None:
        if self.say is not None:
            self.say(way, fc.t, self.down_s if way == "down" else self.up_s, self.transition)

    def draw(self, fc: FrameCtx, scene: Optional[Layer], out: Any, p: float) -> None:
        if scene is None or p <= 0.0:
            self.picture.render(fc, out)
            return
        art, buf = fc.pool.acquire(), fc.pool.acquire()
        try:
            self.picture.render(fc, art)
            scene.render(fc, buf)
            pe = ease(self.transition.easing, p)
            if not self.failed:
                try:
                    self.transition.render(pe, art, buf, out)
                    if getattr(self.transition, "scene_alpha", False):
                        fc.through = scene
                    return
                except Exception as e:                       # noqa: BLE001 - C.1: a failing transition becomes a crossfade
                    self.failed = True
                    fc.failed("transition", self.transition, e, "crossfade")
            fc.ops.crossfade(art, buf, out, pe)
        finally:
            fc.pool.release(art)
            fc.pool.release(buf)

    def close(self, fc: FrameCtx) -> None:
        self.picture.close(fc)
        if self.own:
            fc.retire(self.transition)


class BlackoutLayer(Layer):
    """``a`` going behind the cover (to black, or its ``Cover``); once it is all hidden (``dark``) ``a`` is closed (its GPU
    memory goes back) and the cover stays."""
    switching = True        # (a scene switch is under way: the degradation controller waits)

    def __init__(self, a: Optional[Layer], n_start: int, fade_s: Optional[float] = None, cover: Optional[Black] = None):
        self.a: Optional[Layer] = a
        self.cover = cover or Black()
        self.n_start = n_start
        self.fade_s = self.cover.down_s if fade_s is None else fade_s
        self.dark = False
        self.moving = False

    def give_cover(self) -> Black:
        """The cover, for the switch that follows (it closes it)."""
        c, self.cover = self.cover, Black()
        return c

    def render(self, fc: FrameCtx, out: Any) -> None:
        frames = self.fade_s * fc.fps
        p = 1.0 if frames <= 0 else (fc.n - self.n_start) / frames
        if self.a is None or self.dark or p >= 1.0:
            self.dark = True
            self.cover.draw(fc, None, out, 0.0)
        elif p <= 0.0:
            self.a.render(fc, out)
        else:
            if not self.moving:
                self.moving = True
                self.cover.moves(fc, "down")
            self.cover.draw(fc, self.a, out, 1.0 - p)

    def collapse(self, fc: FrameCtx) -> Layer:
        if self.a is not None:
            if self.dark:
                a, self.a = self.a, None
                a.close(fc)
            else:
                self.a = self.a.collapse(fc)
        return self

    def close(self, fc: FrameCtx) -> None:
        a, self.a = self.a, None
        if a is not None:
            a.close(fc)
        self.give_cover().close(fc)

    def walk(self) -> Iterator[Layer]:
        yield self
        if self.a is not None:
            yield from self.a.walk()

    def describe(self) -> Any:
        name = "cover" if isinstance(self.cover, Cover) else "black"
        return name if self.a is None else {f"to {name}": self.a.describe()}


def _from_black(fc: FrameCtx, layer: Layer, out: Any, p: float) -> None:
    """``layer`` at ``p`` (0 black, 1 itself)."""
    black, buf = fc.pool.acquire(), fc.pool.acquire()
    try:
        layer.render(fc, buf)
        fc.ops.fill(black, (0, 0, 0))
        fc.ops.crossfade(black, buf, out, p)
    finally:
        fc.pool.release(black)
        fc.pool.release(buf)


def hide(a: Layer, n_start: int, cover: Optional[Black] = None) -> BlackoutLayer:
    """``a`` going behind ``cover``; one that is hidden already stays behind its own."""
    if getattr(a, "dark", False):
        return BlackoutLayer(a, n_start, 0.0, a.give_cover() if hasattr(a, "give_cover") else None)
    return BlackoutLayer(a, n_start, None, cover)


class DarkSwitchLayer(TransitionLayer):
    """From one heavy scene to another behind a cover (black, or a picture: ``Cover``): ``a`` is hidden and closed, ``b`` runs
    unseen until it has loaded and settled, then the cover goes.  The two are never rendered in the same frame.
    (``transition`` is not played.)"""

    def __init__(self, a: Layer, b: Layer, transition: Any, n_start: int, *, kind: str, tid: int, notify: Notify):
        if not isinstance(a, BlackoutLayer):
            a = hide(a, n_start)
        super().__init__(a, b, transition, n_start, kind=kind, tid=tid, notify=notify)
        self.n_dark: Optional[int] = None           # b's first (unseen) frame
        self.n_loaded: Optional[int] = None         # ... and the first one it had loaded in
        self.n_up: Optional[int] = None             # where the cover begins to go

    @property
    def switching(self) -> bool:
        return not self.done

    @property
    def dark(self) -> bool:
        return self.a.dark and self.n_up is None

    def give_cover(self) -> Black:
        return self.a.give_cover()

    def _cover(self, on: bool) -> None:
        for layer in self.b.walk():
            if (src := getattr(layer, "source", None)) is not None:
                src.covered = on

    def _loading(self) -> Any:
        """The scene behind the cover that is still loading (it says so itself), if one is."""
        return next((src for layer in self.b.walk() if (src := getattr(layer, "source", None)) is not None
                     and not getattr(layer, "failed", False) and getattr(src, "loading_now", False)), None)

    def _settled(self) -> bool:
        for layer in self.b.walk():
            src = getattr(layer, "source", None)
            if src is not None and not getattr(layer, "failed", False) \
                    and (getattr(src, "long_frames", 0) > 0 or getattr(src, "fitting", False)):
                return False
        return True

    def render(self, fc: FrameCtx, out: Any) -> None:
        if not self.started:
            self.started = True
            self.notify(self.kind, "started", fc.t, self.tid, False)
        if self.done:
            self.b.render(fc, out)
            return
        if not self.a.dark:
            self.a.render(fc, out)
            return
        if self.n_up is None:
            if self.n_dark is None:
                self.n_dark = fc.n
            buf = fc.pool.acquire()
            self._cover(True)
            fc.unseen = True
            try:
                self.b.render(fc, buf)
            finally:
                fc.unseen = False
                fc.pool.release(buf)
            self.a.cover.draw(fc, None, out, 0.0)
            ran, src = (fc.n - self.n_dark) / fc.fps, self._loading()
            if src is not None and ran < LOAD_HOLD_S:
                self.n_loaded = None
                try:
                    src.loading_sign(out)
                except Exception:                            # noqa: BLE001 - a sign, no more
                    log.exception("the loading sign could not be drawn")
                return
            self.n_loaded = fc.n if self.n_loaded is None else self.n_loaded
            ran = (fc.n - self.n_loaded) / fc.fps
            if ran >= DIP_SETTLE_S[1] or (ran >= DIP_SETTLE_S[0] and self._settled()):
                self.n_up = fc.n
                self._cover(False)
                self.a.cover.moves(fc, "up")
            return
        p = (fc.n - self.n_up) / max(1.0, self.a.cover.up_s * fc.fps)
        if p < 1.0:
            self.a.cover.draw(fc, self.b, out, p)
            return
        self.b.render(fc, out)
        self.done = True
        self.done_pts = fc.t
        self.notify(self.kind, "done", fc.t, self.tid, False)


class StillLayer(Layer):
    """A frozen frame (a pooled buffer, released on close): what an exit crossfades from instead of rendering a
    scene that is over its GPU budget (renderer.py)."""

    def __init__(self, buf: Any, release: Callable[[Any], None]):
        self.buf = buf
        self.release = release

    def render(self, fc: FrameCtx, out: Any) -> None:
        if self.buf is None:
            fc.ops.fill(out, (0, 0, 0))
        else:
            fc.ops.copy(self.buf, out)

    def close(self, fc: FrameCtx) -> None:
        buf, self.buf = self.buf, None
        if buf is not None:
            self.release(buf)

    def describe(self) -> Any:
        return "frozen frame"
