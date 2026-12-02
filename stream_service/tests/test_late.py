"""late.py: scenes measured running late on a GPU are picked less there, persisted, decaying, never refused (2 Dec:
song-photos-cube-wall ran north 25% late for a whole song and nothing stopped it coming back)."""
from __future__ import annotations

import pytest

from stream_service import late as L
from stream_service.late import LateStore, late_window

from .test_cue import AUTO, live
from .test_fx_api import client  # noqa: F401 (fixture)


def test_a_late_window_is_late_slots_or_overload_repeats_not_the_fps_step_s_own():
    assert late_window({"frames": 60, "late_pct": 6.0, "repeats": 0}) is True
    assert late_window({"frames": 60, "late_pct": 0.0, "repeats": 6}) is True
    assert late_window({"frames": 60, "late_pct": 1.0, "repeats": 2, "planned_repeats": 30}) is False
    assert late_window({"frames": 5}) is None and late_window(None) is None


def test_scores_weigh_decay_persist_and_never_reach_zero(tmp_path):
    t = [1000.0]
    st = LateStore(tmp_path / "late.json", clock=lambda: t[0])
    assert st.weight(1, "x") == 1.0
    for _ in range(3):
        st.note(1, "x", True)
    assert st.weight(1, "x") == pytest.approx(0.5, abs=0.01) and st.weight(0, "x") == 1.0
    for _ in range(100):
        st.note(1, "x", True)
    assert st.weight(1, "x") == L.FLOOR                                     # never zero
    st.note(1, "y", False)
    assert "y" not in st.snapshot().get("gpu1", {})                         # an on-time scene costs nothing
    t[0] += L.SAVE_S
    assert st.save_due()
    st.save()
    again = LateStore(tmp_path / "late.json", clock=lambda: t[0])
    assert again.weight(1, "x") == L.FLOOR
    for _ in range(5):
        st.note(1, "x", False)                                               # it recovers when it runs on time
    assert st.snapshot()["gpu1"]["x"] == pytest.approx(L.SCORE_MAX - 5 * L.RECOVER, abs=0.1)
    t[0] += 10 * L.HALF_LIFE_S                                               # and decays
    assert again.weight(1, "x") > 0.9


async def test_the_director_picks_a_late_scene_less_on_that_gpu_and_its_heavy_effects_count(client, tmp_path):
    sid, s, eng = await live(client, auto=AUTO, gpu=1)
    mgr = s.mgr
    mgr.late = LateStore(tmp_path / "late.json")
    name = next(iter(mgr.presets.scenes))
    for _ in range(30):
        mgr.late.note(1, name, True)
    assert mgr.scene_weight_on(name, 1) == L.FLOOR and mgr.scene_weight_on(name, 0) == 1.0
    s._cost_memo = None
    assert s.cost_weight("scene", name) == L.FLOOR
    from types import SimpleNamespace
    real = mgr.presets.resolve_scene
    mgr.presets.resolve_scene = lambda n: SimpleNamespace(effects=[SimpleNamespace(effect="cube_grid")]) \
        if n == "with-cube" else real(n)
    try:
        mgr.calibration.entry = lambda n, g: ({"status": "too_slow", "p95": 18.0, "budget_ms": 2.0}
                                              if n == "cube_grid" and g == 1 else None)
        assert mgr.scene_weight_on("with-cube", 1) == pytest.approx((2.0 / 18.0) ** 1.5, rel=0.01)
        assert mgr.scene_weight_on("with-cube", 0) == 1.0                   # the 4060's own calibration: fits
    finally:
        mgr.presets.resolve_scene = real
