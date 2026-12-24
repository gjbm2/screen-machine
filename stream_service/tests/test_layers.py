"""Layer tree: rendering, transition events and pts, nesting, collapse (NumPy fakes, no GPU)."""
from __future__ import annotations

import numpy as np
import pytest

from stream_service.layers import BlackoutLayer, DarkSwitchLayer, FrameCtx, SourceLayer, TransitionLayer

FPS = 10


class Pool:
    def __init__(self):
        self.out = 0

    def acquire(self):
        self.out += 1
        return np.zeros((1, 1, 4), np.float64)

    def release(self, buf):
        self.out -= 1


class Const:
    """A fake source that fills its frame with a constant and records its (t_local, dt) calls."""

    def __init__(self, value):
        self.value = value
        self.calls = []
        self.closed = False
        self.name = f"const{value}"

    def render(self, t_local, dt, out):
        self.calls.append((round(t_local, 6), round(dt, 6)))
        out[...] = self.value

    def close(self):
        self.closed = True


class Mix:
    name = "mix"

    def __init__(self, duration_s, easing="linear"):
        self.duration_s = duration_s
        self.easing = easing
        self.closed = False

    def render(self, p, a, b, out):
        out[...] = a + (b - a) * p

    def close(self):
        self.closed = True


class Recorder:
    def __init__(self):
        self.events = []

    def __call__(self, kind, phase, pts, tid, superseded):
        self.events.append((kind, phase, round(pts, 6), tid, superseded))


def run(root, n0, n1, pool=None):
    pool = pool or Pool()
    fc = FrameCtx(n0, FPS, pool)
    out = np.zeros((1, 1, 4))
    values = {}
    for n in range(n0, n1):
        fc.n = n
        root.render(fc, out)
        values[n] = float(out[0, 0, 0])
        root = root.collapse(fc)
    assert pool.out == 0
    return root, values


def test_source_layer_local_time_and_dt():
    s = Const(1.0)
    root, _ = run(SourceLayer(s, t0=0.5), 5, 9)
    assert s.calls == [(0.0, 0.0), (0.1, 0.1), (0.2, 0.1), (0.3, 0.1)]


def test_transition_progress_events_and_collapse():
    rec = Recorder()
    a, b = Const(0.0), Const(10.0)
    root = TransitionLayer(SourceLayer(a, 0.0), SourceLayer(b, 1.0), Mix(1.0), 10, kind="in", tid=1, notify=rec)
    root, vals = run(root, 10, 25)
    assert vals[10] == 0.0                       # progress 0: pure a (b not rendered)
    assert vals[15] == pytest.approx(5.0)        # half way, linear
    assert vals[20] == 10.0 and vals[24] == 10.0
    assert rec.events == [("in", "started", 1.0, 1, False), ("in", "done", 2.0, 1, False)]
    assert isinstance(root, SourceLayer) and root.source is b   # collapsed to b
    assert a.closed and not b.closed
    assert b.calls[0] == (0.1, 0.0)              # b first rendered one frame into the transition


def test_zero_duration_is_done_on_its_first_frame():
    rec = Recorder()
    root = TransitionLayer(SourceLayer(Const(0.0), 0), SourceLayer(Const(7.0), 3.0), Mix(0.0), 30, kind="out",
                           tid=2, notify=rec)
    root, vals = run(root, 30, 32)
    assert vals[30] == 7.0
    assert rec.events == [("out", "started", 3.0, 2, False), ("out", "done", 3.0, 2, False)]


def test_nested_transition_uses_running_one_as_a():
    rec = Recorder()
    anchor, scene, target = Const(0.0), Const(10.0), Const(20.0)
    t_in = TransitionLayer(SourceLayer(anchor, 0), SourceLayer(scene, 0), Mix(2.0), 0, kind="in", tid=1,
                           notify=rec)
    root, vals = run(t_in, 0, 10)                # in is half done at n=10
    assert vals[9] == pytest.approx(4.5)
    t_out = TransitionLayer(root, SourceLayer(target, 1.0), Mix(1.0), 10, kind="out", tid=2, notify=rec)
    root, vals = run(t_out, 10, 25)
    # n=15: a = in at progress 0.75 (7.5), out at 0.5 -> 13.75
    assert vals[15] == pytest.approx(13.75)
    assert vals[20] == 20.0
    # the in transition was discarded before it finished: done with superseded=True at the out's done frame
    assert ("in", "done", 2.0, 1, True) in rec.events
    assert ("out", "done", 2.0, 2, False) in rec.events
    assert isinstance(root, SourceLayer) and root.source is target
    assert anchor.closed and scene.closed and not target.closed


def test_inner_transition_completing_first_collapses_inside():
    rec = Recorder()
    a, b, c = Const(0.0), Const(10.0), Const(20.0)
    inner = TransitionLayer(SourceLayer(a, 0), SourceLayer(b, 0), Mix(0.5), 0, kind="in", tid=1, notify=rec)
    outer = TransitionLayer(inner, SourceLayer(c, 0), Mix(2.0), 0, kind="scene", tid=2, notify=rec)
    root, vals = run(outer, 0, 8)
    assert rec.events[:3] == [("scene", "started", 0.0, 2, False), ("in", "started", 0.0, 1, False),
                              ("in", "done", 0.5, 1, False)]
    assert isinstance(root, TransitionLayer) and isinstance(root.a, SourceLayer) and root.a.source is b
    assert a.closed


def test_close_reports_unfinished_transitions():
    rec = Recorder()
    t = TransitionLayer(SourceLayer(Const(0), 0), SourceLayer(Const(1), 0), Mix(5.0), 0, kind="scene", tid=7,
                        notify=rec)
    fc = FrameCtx(3, FPS, Pool())
    t.close(fc)
    assert rec.events == [("scene", "started", 0.3, 7, False), ("scene", "done", 0.3, 7, True)]


def test_progress_hits_exactly_one_on_the_frame_grid():
    # 0.1 s at 30 fps is 3.0000000000000004 frames: done must still land on frame +3
    class P:
        duration_s = 0.1
    rec = Recorder()
    t = TransitionLayer(SourceLayer(Const(0), 0), SourceLayer(Const(1), 0), P(), 0, kind="in", tid=1, notify=rec)
    fc = FrameCtx(3, 30, Pool())
    assert t.progress(fc) == 1.0


# -- one heavy scene to another: through black, never both at once ------------------------------------------
class Heavy(Const):
    """Notes the frames it is rendered in; settling for its first ``settle`` renders."""

    def __init__(self, value, settle=0):
        super().__init__(value)
        self.settle, self.frames, self.long_frames = settle, [], 0

    @property
    def fitting(self):
        return len(self.frames) < self.settle

    def render(self, t_local, dt, out):
        super().render(t_local, dt, out)
        self.frames.append(None)


def _switch(root, n0, n1, a, b):
    """-> values, and per frame which of the two rendered."""
    pool = Pool()
    fc = FrameCtx(n0, FPS, pool)
    out, vals, who = np.zeros((1, 1, 4)), {}, {}
    for n in range(n0, n1):
        fc.n = n
        was = len(a.frames), len(b.frames)
        root.render(fc, out)
        who[n] = (len(a.frames) > was[0], len(b.frames) > was[1])
        vals[n] = float(out[0, 0, 0])
        if who[n][1]:
            assert a.closed                         # the old one is gone before the new one is first drawn
        root = root.collapse(fc)
    assert pool.out == 0
    return root, vals, who


def test_heavy_switch_never_draws_both_and_waits_for_the_new_scene_to_settle():
    rec = Recorder()
    a, b = Heavy(10.0), Heavy(20.0, settle=8)
    root = DarkSwitchLayer(SourceLayer(a, 0.0), SourceLayer(b, 0.0), Mix(1.0), 0, kind="scene", tid=5, notify=rec)
    assert root.switching
    root, vals, who = _switch(root, 0, 40, a, b)
    assert not any(x and y for x, y in who.values())
    assert vals[0] == 10.0 and 0.0 < vals[3] < 10.0                 # fading out
    assert all(vals[n] == 0.0 for n in range(6, 14))                # dark while the new one settles
    ups = [n for n in vals if n > 6 and vals[n] > 0.0]
    assert ups[0] >= 14 and vals[ups[0]] < 20.0 and vals[39] == 20.0
    assert [e[:2] + e[3:] for e in rec.events] == [("scene", "started", 5, False), ("scene", "done", 5, False)]
    assert isinstance(root, SourceLayer) and root.source is b and not b.closed


def test_heavy_switch_does_not_wait_for_ever():
    a, b = Heavy(10.0), Heavy(20.0, settle=10**6)
    root = DarkSwitchLayer(SourceLayer(a, 0.0), SourceLayer(b, 0.0), Mix(1.0), 0, kind="scene", tid=5,
                           notify=Recorder())
    _, vals, _ = _switch(root, 0, 60, a, b)
    assert vals[59] == 20.0


def test_blackout_first_then_the_switch_and_a_second_one_over_it():
    rec = Recorder()
    a, b, c = Heavy(10.0), Heavy(20.0), Heavy(30.0)
    root, vals, _ = _switch(BlackoutLayer(SourceLayer(a, 0.0), 0), 0, 30, a, b)
    assert a.closed and vals[29] == 0.0 and [x.describe() for x in root.walk()] == ["black"]
    root = DarkSwitchLayer(root, SourceLayer(b, 3.0), Mix(1.0), 30, kind="scene", tid=6, notify=rec)
    root, vals, who = _switch(root, 30, 36, a, b)
    assert who[30] == (False, True)                                 # already dark: no second fade out
    root = DarkSwitchLayer(root, SourceLayer(c, 3.6), Mix(1.0), 36, kind="scene", tid=7, notify=rec)
    root, vals, who = _switch(root, 36, 80, b, c)
    assert not any(x and y for x, y in who.values()) and vals[79] == 30.0
    assert ("scene", "done", 6, True) in [e[:2] + e[3:] for e in rec.events]


def test_a_render_that_is_not_shown_is_not_judged():
    from types import SimpleNamespace
    lay = SourceLayer(Const(1.0), 0.0)
    fc = FrameCtx(0, 60, Pool())
    fc.unseen = True
    for i in range(1, 60):
        lay.gpu_stat = SimpleNamespace(samples=i, cpu_ms=80.0, gpu_bound_ms=80.0, frame_total=None)
        lay._adapt_rate(fc)
    assert lay.rate_div == 1 and lay.cost_ema is None
