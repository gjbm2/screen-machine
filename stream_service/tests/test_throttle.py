"""throttle.py: the Room page's Throttle GPU switch (owner, 4 Dec).  Off, nothing changes; on, a plug-in heavy on the
room's slowest GPU is picked far less often, unless the owner rated it 3 stars or more; nothing is ever refused."""
from __future__ import annotations

import json

import pytest

from stream_service import throttle as T
from stream_service.ratings import Ratings
from stream_service.throttle import Throttle

from .test_cue import AUTO, live
from .test_fx_api import client  # noqa: F401 (fixture)


def test_off_is_neutral_on_turns_heavy_ones_down_and_stars_spare_them(tmp_path):
    th = Throttle(None, tmp_path / "throttle_gpu.json")
    assert th.on is False and th.weight("effect", 99.0) == 1.0              # as it starts: off
    th.set(True)
    assert th.weight("effect", 3.9) == 1.0 and th.weight("effect", 4.0) == 0.1
    assert th.weight("source", 7.9) == 1.0 and th.weight("source", 8.0) == 0.1 and th.weight("scene", 20.0) == 0.1
    assert th.weight("effect", 18.0, stars=2) == 0.1 and th.weight("effect", 18.0, stars=3) == 1.0
    assert th.weight("transition", 80.0) == 1.0                             # transitions have their own cost weight
    assert th.weight("effect", 1e9) > 0.0                                   # never refused


def test_the_switch_survives_a_restart_and_the_numbers_are_config(tmp_path):
    state, table = tmp_path / "state" / "throttle_gpu.json", tmp_path / "throttle_gpu.json"
    th = Throttle(table, state)
    th.set(True)
    again = Throttle(table, state)
    assert again.on is True and again.at is not None
    again.set(False)
    assert Throttle(table, state).on is False
    table.write_text(json.dumps({"effect_ms": 6, "scene_ms": "x", "weight": 0, "spare_stars": 4}))
    th2 = Throttle(table, state)
    assert th2.table() == {"effect_ms": 6.0, "scene_ms": 8.0, "weight": 0.1, "spare_stars": 4}   # bad values: defaults
    assert T.parse_table(None) == T.DEFAULTS


async def test_the_directors_weigh_by_the_rooms_slowest_gpu_and_the_route_flips_it(client, tmp_path):
    sid, s, eng = await live(client, auto=AUTO, gpu=1)
    mgr = s.mgr
    mgr.throttle = Throttle(None, tmp_path / "throttle_gpu.json")
    (tmp_path / "ratings.json").write_text(json.dumps({"ratings": {"effect/loved": {"stars": 4},
                                                                   "scene/meh": {"stars": 2}}}))
    mgr.ratings = Ratings(tmp_path / "ratings.json")
    cal = {"heavy_fx": {"kind": "effect", "gpu0": {"status": "ok", "p95": 2.8}, "gpu1": {"status": "too_slow", "p95": 10.0}},
           "loved": {"kind": "effect", "gpu1": {"status": "too_slow", "p95": 12.0}},
           "light_fx": {"kind": "effect", "gpu1": {"status": "ok", "p95": 1.0}},
           "meh": {"kind": "source", "gpu1": {"status": "too_slow", "p95": 23.0}},
           "hung_fx": {"kind": "effect", "gpu1": {"status": "hung", "p95": 900.0}}}
    mgr.calibration.plugins = lambda: cal
    mgr.calibration.entry = lambda n, g: (cal.get(n) or {}).get(f"gpu{g}")
    s.pixels_ratio = lambda: 1.0                                            # a 4K screen (bench costs are 4K ms)
    unrated, two = mgr.rating_weight("effect", "heavy_fx"), mgr.rating_weight("source", "meh")
    assert s.rate_weight("effect", "heavy_fx") == unrated                   # off: the stars alone
    r = await client.put("/api/throttle", json={"on": True})
    view = await r.json()
    assert r.status == 200 and view["on"] is True
    assert view["turned_down"] == {"effects": 1, "scenes": 1} and view["spared"] == {"effects": 1, "scenes": 0}
    assert s.rate_weight("effect", "heavy_fx") == pytest.approx(unrated * 0.1)   # this screen is on GPU 1
    assert s.rate_weight("source", "meh") == pytest.approx(two * 0.1)
    assert s.rate_weight("effect", "loved") == mgr.rating_weight("effect", "loved")   # 4 stars: spared
    assert s.rate_weight("effect", "light_fx") == unrated and s.rate_weight("effect", "hung_fx") == unrated
    assert mgr.throttle_weight("effect", "heavy_fx", (0,)) == 1.0           # the 4060 alone holds it
    assert (await client.put("/api/throttle", json={"on": "yes"})).status == 400
    r = await client.put("/api/throttle", json={"on": False})
    assert (await r.json())["on"] is False and (await (await client.get("/api/throttle")).json())["on"] is False
    assert s.rate_weight("effect", "heavy_fx") == unrated


def test_a_machines_numbers_override_the_shared_table(tmp_path):
    """owner, 7 Dec: the deployment's live/throttle_gpu.json over config/live's, keys it names only."""
    shared = tmp_path / "throttle_gpu.json"
    shared.write_text(json.dumps({"effect_ms": 4.0, "scene_ms": 8.0, "weight": 0.1, "spare_stars": 3}))
    over = tmp_path / "machine.json"
    over.write_text(json.dumps({"scene_ms": 3.0, "weight": 0.001}))
    th = Throttle(shared, tmp_path / "state.json", over)
    th.set(True)
    t = th.table()
    assert (t["effect_ms"], t["scene_ms"], t["weight"], t["spare_stars"]) == (4.0, 3.0, 0.001, 3)
    assert th.weight("source", 3.5) == 0.001
    assert Throttle(shared, tmp_path / "s2.json").table()["scene_ms"] == 8.0         # elsewhere: as shared


def test_the_override_is_the_deployments_only_for_the_shared_config_dir(tmp_path):
    from stream_service.switches import DEFAULT_DIR, deployment_override
    assert deployment_override(tmp_path, "ratings.json") is None                      # a test's own dir: none
    p = deployment_override(DEFAULT_DIR, "ratings.json")
    assert p is None or (p.name == "ratings.json" and p.parent.name == "live" and "deployments" in p.parts)
