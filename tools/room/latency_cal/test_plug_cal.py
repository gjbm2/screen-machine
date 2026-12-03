"""plug_cal.py offline: the robust statistics, the nightly pool, the latency.json entry and writer, the guards and the
flip plan, and analyse() on a simulated sensor with planted on/off latencies. No room_service, no plug, no box.

  flock /tmp/claude-1000/sm-build.lock nice -n 19 .venv/bin/python -m pytest -q -p no:cacheprovider \
      tools/room/latency_cal/test_plug_cal.py
"""
import datetime as dt
import json
import random

import pytest

import calibrate as cal
import plug_cal as pc
from test_hue_cal import simulate_sensor

PLUG = "xmas"
NOW = dt.datetime(2026, 12, 4, 3, 0, tzinfo=dt.timezone.utc)


# ---------------------------------------------------------------- statistics

def test_robust_stats_leaves_out_a_late_flip():
    xs = [400, 410, 395, 405, 402, 398, 1900]                  # one flip the plug retried
    s = pc.robust_stats(xs)
    assert s["n"] == 6 and s["rejected"] == 1
    assert s["median"] == pytest.approx(401, abs=1)
    assert s["jitter"] < 15
    assert pc.robust_stats([]) is None
    assert pc.robust_stats([300, 310])["n"] == 2               # too few to judge outliers: all kept


def test_edges_from_rows_by_direction_detected_only():
    rows = [{"dir": "rise", "detected": True, "t10_ms": 300.0, "t50_ms": 350.0, "t90_ms": 420.0},
            {"dir": "fall", "detected": True, "t10_ms": 100.0, "t50_ms": 150.0, "t90_ms": None},
            {"dir": "rise", "detected": False}]
    e = pc.edges_from_rows(rows)
    assert e["rise"]["t50"] == [350.0] and e["fall"]["t50"] == [150.0] and e["fall"]["t90"] == []


def _line(run, at, on, off, plug=PLUG):
    return {"run": run, "plug": plug, "measured_at": at.isoformat(), "run_dir": f"/x/{run}",
            "edges": {"rise": {"t10": [v - 40 for v in on], "t50": on, "t90": [v + 60 for v in on]},
                      "fall": {"t10": [v - 20 for v in off], "t50": off, "t90": [v + 30 for v in off]}}}


def test_pool_keeps_recent_runs_of_this_plug_newest_last():
    hist = [_line("old", NOW - dt.timedelta(days=30), [999] * 4, [999] * 4),
            _line("other", NOW - dt.timedelta(days=1), [1] * 4, [1] * 4, plug="hazer"),
            *[_line(f"n{i}", NOW - dt.timedelta(days=9 - i), [400 + i] * 4, [200 + i] * 4) for i in range(9)]]
    p = pc.pool(hist, PLUG, now=NOW, days=14, max_runs=7)
    assert p["runs"] == [f"n{i}" for i in range(2, 9)]
    assert len(p["rise"]["t50"]) == 28 and 999 not in p["rise"]["t50"]
    assert p["latest"]["run"] == "n8"


def test_output_entry_on_off_leads_and_writer(tmp_path):
    rng = random.Random(3)
    hist = [_line(f"n{i}", NOW - dt.timedelta(days=i), [rng.gauss(620, 20) for _ in range(8)],
                  [rng.gauss(180, 10) for _ in range(8)]) for i in range(3)]
    entry = pc.output_entry(pc.pool(hist, PLUG, now=NOW), PLUG)
    assert entry["on_ms"] == pytest.approx(620, abs=15) and entry["off_ms"] == pytest.approx(180, abs=10)
    assert entry["rise"]["n"] == entry["fall"]["n"] == 24 and entry["runs"] == 3
    assert entry["target"] == "plug.xmas" and entry["zero"] == pc.ZERO
    assert pc.output_entry(pc.pool(hist[:0], PLUG, now=NOW), PLUG) is None

    path = tmp_path / "latency.json"
    path.write_text(json.dumps({"version": 2, "screens": {"s": 1}, "outputs": {"hue": {"intensity": {"x": 1}}}}))
    assert pc.should_write(None, entry)
    assert pc.update_latency_json(PLUG, entry, str(path)) == "outputs.plug:xmas.power"
    got = json.loads(path.read_text())
    assert got["screens"] == {"s": 1} and got["outputs"]["hue"] == {"intensity": {"x": 1}}
    assert got["outputs"]["plug:xmas"]["power"]["on_ms"] == entry["on_ms"]
    assert not pc.should_write(entry, {**entry, "on_ms": entry["on_ms"] + 5})
    assert pc.should_write(entry, {**entry, "off_ms": entry["off_ms"] - 12})


# ---------------------------------------------------------------- the measurement, simulated

def test_analyse_recovers_planted_on_and_off_latencies():
    rng = random.Random(11)
    offset_ms, on_ms, off_ms = -49.6, 640.0, 210.0
    at, pulses, steps = 1_796_000_000_000_000_000, [], []
    plan = pc.plan_flips(pc.ON, 10, 5.0, 0.5, rng)
    for i, (gap, value) in enumerate(plan):
        at += int(gap * 1e9)
        pulses.append({"i": i, "c": "#ffffff" if value == pc.ON else "#000000",
                       "value": value, "at_ns": at, "t_cmd_ms": at / 1e6})
        steps.append((at / 1e6 + offset_ms + (on_ms if value == pc.ON else off_ms), 1.0 if value == pc.ON else 0.0))
    samples = cal.parse_samples(simulate_sensor([(steps[0][0] - 3000, 1.0)] + steps, lux=8.0))
    sync = {"offset_box_minus_wsl_ms": offset_ms, "offset_uncertainty_ms": 1.0, "perf_minus_date_ms": 0.0}
    rows, s = cal.analyse(samples, pulses, sync)
    assert s["detected"] == 20
    e = pc.edges_from_rows(rows)
    assert pc.robust_stats(e["rise"]["t50"])["median"] == pytest.approx(on_ms, abs=15)
    assert pc.robust_stats(e["fall"]["t50"])["median"] == pytest.approx(off_ms, abs=15)


# ---------------------------------------------------------------- guards and the plan

def _status(**over):
    st = {"mode": {"current": "gallery", "default": "gallery", "target": None, "transition": None,
                   "since_age_s": 20000},
          "screens": {"north-screen": {"desired": "art", "observed": {"layer": "art", "session": None}}},
          "subsystems": {
              "plug": {"members": {PLUG: {"believed": "on", "confidence": "confirmed", "desired": None,
                                          "policy": None, "inflight": None, "sent_age_s": None}}},
              "hue": {"members": {"ne": {"sent_age_s": 18000}}},
              "diag": {"members": {"north-screen": {"sent_age_s": 3}}}}}
    for k, v in over.items():
        cur = st
        *path, last = k.split("__")
        for p in path:
            cur = cur[p]
        cur[last] = v
    return st


NIGHT = dt.datetime(2026, 12, 4, 3, 0)
QUIET = {"recording": False}
KARAOKE = {"player": {"state": "stopped", "song_id": None}}


def test_guard_passes_a_quiet_night_and_ignores_housekeeping():
    assert pc.guard(_status(), QUIET, KARAOKE, PLUG, 3600, NIGHT, "02:00-05:30") == []
    assert pc.guard(_status(), QUIET, RuntimeError("flask down"), PLUG, 3600, NIGHT, "02:00-05:30") == []


@pytest.mark.parametrize("change,word", [
    ({"mode__current": "party"}, "not its default"),
    ({"mode__since_age_s": 120}, "mode changed"),
    ({"screens": {"north-screen": {"desired": "live", "observed": {"layer": "live"}}}}, "live"),
    ({"subsystems__plug__members": {PLUG: {"believed": "on", "confidence": "confirmed", "desired": "on"}}},
     "a mode sets the plug"),
    ({"subsystems__plug__members": {PLUG: {"believed": None, "confidence": "unknown"}}}, "can't be put back"),
    ({"subsystems__hue__members": {"ne": {"sent_age_s": 300}}}, "touched"),
    ({"subsystems__plug__members": {}}, "no plug"),
])
def test_guard_refuses(change, word):
    why = pc.guard(_status(**change), QUIET, KARAOKE, PLUG, 3600, NIGHT, "02:00-05:30")
    assert any(word in w for w in why), why


def test_guard_session_karaoke_and_window():
    g = lambda **k: pc.guard(_status(), k.get("s", QUIET), k.get("k", KARAOKE), PLUG, 3600, k.get("t", NIGHT),
                             "02:00-05:30", k.get("any", False))
    assert any("recording" in w for w in g(s={"recording": True, "id": "x"}))
    assert any("session" in w for w in g(s=RuntimeError("show down")))
    assert any("karaoke" in w for w in g(k={"player": {"state": "playing", "song_id": "k1"}}))
    assert any("window" in w for w in g(t=dt.datetime(2026, 12, 4, 0, 40)))
    assert g(t=dt.datetime(2026, 12, 4, 0, 40), any=True) == []
    assert pc.in_window(dt.datetime(2026, 12, 4, 23, 30), "23:00-01:00")


def test_plan_alternates_from_the_other_state_and_ends_where_it_started():
    for start in (pc.ON, pc.OFF):
        plan = pc.plan_flips(start, 4, 5.0, 0.5, random.Random(1))
        vals = [v for _, v in plan]
        assert len(vals) == 8 and vals[0] != start and vals[-1] == start
        assert all(a != b for a, b in zip(vals, vals[1:]))
        assert all(4.5 <= g <= 5.5 for g, _ in plan)
