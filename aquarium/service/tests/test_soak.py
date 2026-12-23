"""The long-run checker's arithmetic: gaps, pictures, trends and the verdict."""
import copy

import numpy as np
import pytest

from aquarium.service import protocol as P
from aquarium.tools import soak


def feed(f, seqs, t0=100.0, world=0.0, flags=0, late=()):
    for i in seqs:
        f.frame(P.Header(P.VIDEO, flags, 1000, i, world + i / 60, 0, 1), t0 + i / 60 + (0.2 if i in late else 0.0))


# ---------------------------------------------------------------- frames

def test_a_clean_minute():
    f = soak.Frames()
    f.live(60)
    feed(f, range(3600))
    m = f.take(160.0, 60.0)
    assert (m["frames"], m["missed"], m["late"], m["cuts"]) == (3600, 0, 0, 0)
    assert m["gap_s"] == pytest.approx(1 / 60, abs=0.001) and m["mbps"] == 0.5


def test_missed_numbers_and_late_arrivals():
    f = soak.Frames()
    f.live(60)
    feed(f, [i for i in range(600) if i not in (50, 200, 201, 202)], late=(400,))
    m = f.take(110.0, 10.0)
    assert (m["missed"], m["skips"], m["worst_miss"], m["late"]) == (4, 2, 3, 1)
    assert m["late_max_ms"] == pytest.approx(200, abs=1)


def test_a_new_source_starts_its_numbers_and_its_clock_again():
    f = soak.Frames()
    f.live(60)
    feed(f, range(500, 600))
    f.live(60)
    feed(f, range(0, 60), t0=112.0, world=5000.0)
    m = f.take(113.0, 13.0)
    assert m["missed"] == 0 and m["late"] == 0
    assert m["gap_s"] == pytest.approx(2.017, abs=0.01)         # the outage is a gap all the same


def test_frames_lost_at_a_cut_off_are_missed_whoever_cut():
    f = soak.Frames()
    f.live(60)
    feed(f, range(10))
    feed(f, [70], flags=P.KEY | P.DISCONTINUITY)
    m = f.take(101.2, 1.2)
    assert (m["missed"], m["worst_miss"], m["cuts"], m["keys"]) == (60, 60, 1, 1)


def test_video_that_slips_behind_world_time_shows_over_the_minutes():
    f = soak.Frames()
    f.live(60)
    feed(f, range(20))
    assert f.take(100.4, 0.4)["clock_drift_ms"] is None          # too little to call usual
    feed(f, range(20, 620))
    assert f.take(111.0, 10.6)["clock_drift_ms"] == 0
    feed(f, range(620, 1220), t0=100.4)
    m = f.take(121.0, 10.0)
    assert m["clock_drift_ms"] == pytest.approx(400, abs=1) and m["late"] == 0
    f.live(60)
    feed(f, range(600), t0=130.0)
    assert f.take(140.0, 19.0)["clock_drift_ms"] == 0            # another source, another zero


def test_a_stall_is_counted_while_it_lasts_and_runs_on_over_the_minute():
    f = soak.Frames()
    f.live(60)
    assert f.take(100.0, 60.0)["gap_s"] is None                 # nothing has come yet: not a gap
    feed(f, range(60))
    assert f.take(131.0, 31.0)["gap_s"] == pytest.approx(30.0, abs=0.1)
    m = f.take(191.0, 60.0)
    assert m["frames"] == 0 and m["gap_s"] == pytest.approx(90.0, abs=0.1)


# ---------------------------------------------------------------- pictures

def scene(speed, n=21, w=320, h=180):
    """A soft pattern moving ``speed`` pixels a frame."""
    x = np.arange(w)[None, :] - speed * np.arange(n)[:, None]
    row = 128 + 60 * np.sin(x / 40) + 30 * np.sin(x / 23 + 1)
    return np.repeat(np.repeat(row[:, None, :, None], h, 1), 3, 3).astype(np.uint8)


def test_motion_and_pace_rise_with_speed_and_pace_ignores_contrast():
    seqs = list(range(21))
    slow, fast, faster = (soak.motion(scene(v), seqs) for v in (0.5, 2, 8))
    assert slow["motion"] < fast["motion"] < faster["motion"] and slow["pace"] < faster["pace"]
    dim = soak.motion((scene(2) * 0.5).astype(np.uint8), seqs)
    assert dim["motion"] == pytest.approx(fast["motion"] / 2, rel=0.1) and dim["pace"] == pytest.approx(fast["pace"], rel=0.1)
    assert soak.motion(np.repeat(scene(0, 1), 21, 0), seqs) == {"motion": 0.0, "pace": None, "frames": 20}


def test_a_missing_frame_does_not_look_like_speed():
    whole = soak.motion(scene(1), list(range(21)))
    half = soak.motion(scene(2), list(range(0, 42, 2)))         # every other frame of the same movement
    assert half["motion"] == pytest.approx(whole["motion"], rel=0.1)


def test_a_pictures_numbers():
    black, y = soak.measure(np.zeros((90, 160, 3), np.uint8), None)
    assert black == {"mean": 0.0, "std": 0.0, "white": 0.0, "rgb": [0.0, 0.0, 0.0], "diff": None}
    white, _ = soak.measure(np.full((90, 160, 3), 255, np.uint8), y)
    assert white["white"] == 1.0 and white["diff"] == pytest.approx(255, abs=0.1)


# ---------------------------------------------------------------- trends

def test_slope_shrugs_off_odd_minutes_and_long_runs():
    x = np.arange(5000) / 60
    y = 5000 + 12.0 * x + np.random.default_rng(1).normal(0, 20, 5000)
    y[::50] += 3000
    assert soak.slope(list(x), list(y)) == pytest.approx(12.0, abs=0.5)
    assert soak.slope([0.0], [1.0]) is None


def test_growth():
    assert soak.growth([1, 1, 1, 5, 5, 5, 3, 3, 3]) == 3
    assert soak.growth([1, 2]) is None and soak.growth([0] * 9) is None


def test_a_leak_is_looked_for_in_ever_shorter_ends_of_the_run():
    x = [m / 60 for m in range(720)]
    got = soak.windows(x, [5000 + 2000 * max(0, h - 11) for h in x])
    assert [round(h, 1) for h, *_ in got] == [12.0, 6.0, 3.0, 1.5]
    assert got[0][1] == pytest.approx(0, abs=1) and got[-1][1] > 900 and got[-1][2] == pytest.approx(1900, abs=100)
    assert soak.windows(x[:30], [0.0] * 30) == []


def test_the_longest_run_of_one_engine():
    rows = [{"engine": {"run": r}} for r in ("a", "a", None, "b", "b", "b", "a")]
    assert soak.longest(rows, "engine.run") == rows[3:6]


# ---------------------------------------------------------------- the verdict

def minutes(n=120, **change):
    """A good soak; ``change`` maps a path (dots as __) to a value or a function of the minute."""
    rows = []
    for m in range(1, n + 1):
        r = {"min": m, "at": "2026-12-23T12:00:00", "seconds": 60.0, "events": [],
             "screens": {"vj": {"frames": 3600, "fps_due": 60, "missed": 0, "worst_miss": 0, "gap_s": 0.03, "cuts": 0, "late": 0,
                                "clock_drift_ms": 0.0, "late_max_ms": 9.0, "picture": {"mean": 100.0, "std": 30.0, "white": 0.0, "diff": 4.0},
                                **({"motion": {"motion": 2.0, "pace": 0.2}} if m % 5 == 1 else {})}},
             "views": {}, "day": None,
             "engine": {"kind": "unreal", "state": "live", "run": "a", "crashes": 0, "starts": 0, "gpu_ms": 14.0,
                        "private_mb": 5000.0, "gpu_all_mb": 4000.0, "feed_age_ms_max": 9.0},
             "world": {"pid": 7, "age_s": 0.01, "rss_mb": 120.0, "p99_ms": 6.0, "late": 0, "restarts": 0},
             "service": {"pid": 6, "rss_mb": 55.0, "restarts": 0},
             "gpus": [{"temp_c": 80.0, "core_mhz": 2000.0, "limit_w": 60.0, "default_w": 60.0}], "checker": {"cpu": 0.05, "lag_ms": 3.0}}
        for path, v in change.items():
            *up, leaf = path.split("__")
            d = r
            for k in up:
                d = d.get(k, {})
            if leaf in d:
                d[leaf] = v(m) if callable(v) else v
        rows.append(r)
    rows[-1]["end"] = soak.TIME_UP
    return rows


def failed(rows):
    good, text = soak.verdict(rows)
    lines = [x[5:].split(":  ")[0].strip() for x in text.splitlines() if x.startswith("FAIL ")]
    assert (good is False) == bool(lines) and text.startswith({True: "PASS", False: "FAIL", None: "TOO SHORT"}[good])
    return lines


def test_a_good_soak_passes():
    assert soak.verdict(minutes())[0] is True and failed(minutes()) == []


@pytest.mark.parametrize("change, what", [
    ({"engine__private_mb": lambda m: 5000 + 3 * m}, "the engine's memory"),
    ({"engine__gpu_all_mb": lambda m: 4000 + 2 * m}, "the engine's GPU memory"),
    ({"world__rss_mb": lambda m: 120 + m / 3}, "the world's memory"),
    ({"service__rss_mb": lambda m: 55 + m / 3}, "the service's memory"),
    ({"screens__vj__frames": lambda m: 2900}, "vj: frames"),
    ({"screens__vj__gap_s": lambda m: 11.0 if m == 50 else 0.03}, "vj: longest gap"),
    ({"screens__vj__late": 300}, "vj: late"),
    ({"screens__vj__clock_drift_ms": lambda m: 40.0 * (m // 10)}, "vj: late"),
    ({"world__age_s": lambda m: max(0.01, 60.0 * (m - 20))}, "the animals' news"),
    ({"engine__feed_age_ms_max": lambda m: 9000.0 if m == 70 else 9.0}, "the animals' news"),
    ({"screens__vj__picture": lambda m: {"error": "no key frame came"}}, "vj: looks"),
    ({"screens__vj__picture": lambda m: {"mean": 100.0, "std": 30.0, "white": 0.0, "diff": 4.0} if m < 6 else {}}, "vj: looks"),
    ({"screens__vj__motion": lambda m: {"error": "3 usable frames in a row"}}, "vj: looks"),
    ({"engine__private_mb": None}, "the engine's memory"),
    ({"engine__gpu_all_mb": lambda m: 4000.0 if m < 30 else None}, "the engine's GPU memory"),
    ({"world__rss_mb": None}, "the world's memory"),
    ({"service__rss_mb": None}, "the service's memory"),
    ({"engine__gpu_ms": None}, "GPU time a frame"),
    ({"world__p99_ms": None}, "world tick"),
    ({"gpus": []}, "the graphics card"),
    ({"screens__vj__picture__mean": lambda m: 2.0 if m == 9 else 100.0}, "vj: pictures"),
    ({"screens__vj__picture__white": lambda m: 0.6 if m == 9 else 0.0}, "vj: pictures"),
    ({"screens__vj__picture__diff": lambda m: 0.05 if m in (60, 61) else 4.0}, "vj: pictures"),
    ({"screens__vj__picture__mean": lambda m: 100 - m / 2}, "vj: brightness"),
    ({"screens__vj__motion__motion": lambda m: 0.5 + m / 30}, "vj: motion"),
    ({"screens__vj__motion__pace": lambda m: 0.1 + m / 200}, "vj: pace"),
    ({"engine__crashes": lambda m: int(m == 30)}, "engine failures"),
    ({"world__restarts": lambda m: int(m == 30)}, "world restarts"),
    ({"service__restarts": lambda m: int(m == 30)}, "service restarts"),
    ({"world__p99_ms": 20.0}, "world tick"),
    ({"engine__gpu_ms": lambda m: 10 + m / 10}, "GPU time a frame"),
    ({"gpus": [{"temp_c": 93.0, "core_mhz": 900.0, "limit_w": 60.0, "default_w": 60.0}]}, "GPU temperature"),
    ({"gpus": [{"temp_c": 60.0, "core_mhz": 400.0, "limit_w": 20.0, "default_w": 60.0}]}, "GPU power limit"),
])
def test_each_fault_fails_its_own_check(change, what):
    assert failed(minutes(**change)) == [what]


@pytest.mark.parametrize("path, most, what", [("engine__private_mb", 2000, "the engine's memory"),
                                              ("engine__gpu_all_mb", 750, "the engine's GPU memory")])
@pytest.mark.parametrize("start", [2, 8, 9, 10, 11])
def test_a_leak_that_begins_late_is_caught(path, most, what, start):
    assert failed(minutes(720, **{path: lambda m: 4000 + most * max(0, m / 60 - start)})) == [what]


@pytest.mark.parametrize("at", [100, 300, 500, 540, 600])
def test_one_step_up_before_the_last_hour_is_no_leak(at):
    noise = np.random.default_rng(at).normal(0, 40, 721)
    assert failed(minutes(720, engine__private_mb=lambda m: 5000 + 600 * (m > at) + noise[m])) == []


def test_a_rise_too_big_for_one_step_fails_though_it_has_ended():
    assert failed(minutes(720, engine__private_mb=lambda m: 5000 + 2000 * min(max(0, m / 60 - 9), 1.5))) == ["the engine's memory"]


def test_an_odd_minute_and_a_warm_up_are_no_trend():
    assert failed(minutes(engine__private_mb=lambda m: 3000 + 200 * min(m, 10) + 800 * (m == 70))) == []


def test_a_day_passing_is_not_a_drift_but_a_dimmer_second_day_is():
    def light(m):
        return 60 + 40 * np.cos(m / 60 / 24 * 2 * np.pi)
    day = {"day": lambda m: {"hour": (12 + m / 60) % 24}, "screens__vj__picture__mean": light}
    good, text = soak.verdict(minutes(10 * 60, **day))
    assert good and "no earlier day" in text
    assert failed(minutes(40 * 60, **day)) == []
    day["screens__vj__picture__mean"] = lambda m: light(m) * (0.6 if m > 24 * 60 else 1)
    assert failed(minutes(40 * 60, **day)) == ["vj: brightness"]


def test_a_leak_is_measured_in_the_longest_run_not_across_a_restart():
    rows = minutes(engine__run=lambda m: "a" if m <= 40 else "b", engine__private_mb=lambda m: 9000 if m <= 40 else 5000)
    assert failed(rows) == []


def test_short_or_unwatched_runs_say_what_they_could_not_judge():
    good, text = soak.verdict(minutes(5))
    assert good is None and "too short for a trend" in text and "not judged" in text
    rows = minutes(5)
    for r in rows:
        r["screens"] = {}
    assert failed(rows) == ["frames"]
    for r in rows:
        r["views"] = {"vj": {"frames": 3600, "missed": 0, "fps_due": 60, "steady": True}}
    assert failed(rows) == []
    for r in rows:                          # screens that were watched once, and an engine that is off
        r["views"]["vj"]["steady"] = False
    assert failed(rows) == ["frames"]


def test_a_few_pictures_that_did_not_come_are_forgiven():
    seen = {"mean": 100.0, "std": 30.0, "white": 0.0, "diff": 4.0}
    odd = minutes(120, screens__vj__picture=lambda m: seen if m % 12 else {"error": "x"})
    assert failed(odd) == [] and "a picture in 109 of 119 minutes" in soak.verdict(odd)[1]


def test_cut_offs_say_whose_frames_were_lost():
    rows = minutes(120, screens__vj__cuts=lambda m: int(m in (50, 60)), screens__vj__missed=lambda m: 40 if m in (50, 60) else 0)
    for r in rows:
        r["views"] = {"vj": {"missed": 40 if r["min"] == 50 else 0}}
    good, text = soak.verdict(rows)
    assert good and "vj: cut-offs:" in text and "about 40 of the missed frames were lost on the way" in text


def test_what_happened_keeps_the_crash_among_a_nights_settings():
    rows = minutes(720, engine__crashes=lambda m: int(m == 360))
    for r in rows:
        r["events"] = [[r["min"] * 60, 'settings: {"fog.sigma": 0.1}']]
    rows[359]["events"].append([21600, "engine: failed: no video for 10 s"])
    text = soak.verdict(rows)[1]
    assert "360.0 min  engine: failed" in text and "720 changes of settings" in text and len(text.splitlines()) < 60


def test_no_frame_at_all_and_a_service_that_went_away_fail():
    assert "vj: frames" in failed(minutes(5, screens__vj__frames=0))
    rows = minutes(5)
    rows[-1]["end"] = "the service went away"
    assert failed(rows) == ["end"]


def test_the_start_up_is_not_held_against_it_but_an_outage_is():
    late = minutes(20, screens__vj__frames=lambda m: 0 if m < 4 else 500 if m == 4 else 3600)
    assert failed(late) == []
    out = copy.deepcopy(minutes(20, screens__vj__frames=lambda m: 0 if m in (8, 9) else 3600))
    assert failed(out) == ["vj: frames"]


def test_counters_that_start_again_from_nought():
    s = soak.Soak.__new__(soak.Soak)
    s.last = {}
    assert [s.rise("x", v) for v in (3, 5, None, 5, 1, 2)] == [0, 2, 0, 0, 1, 1]


def test_a_failure_is_counted_with_the_start_that_follows_it():
    s = soak.Soak("", "", [], 1)

    def crashes(starts, failures, up, world=None):
        s.status({"uptime_s": up, "sets": {}, "views": {}, "world": world,
                  "engine": {"state": "live", "why": "", "starts": starts, "failures": failures, "stats": None, "problems": None}})
        return s.polls[-1]["crashes"], s.polls[-1]["world_restarts"], s.polls[-1]["service_restarts"]
    assert crashes(0, 0, 10) == (0, 0, 0) and crashes(1, 0, 20, {"restarts": 2}) == (0, 2, 0)
    assert crashes(2, 1, 30, {"restarts": 2}) == (1, 0, 0) and crashes(2, 1, 40, {"restarts": 2}) == (0, 0, 0)
    assert crashes(3, 1, 200, {"restarts": 0}) == (1, 0, 0)         # cleared and failed again between two looks
    assert crashes(1, 0, 5) == (0, 0, 1)


def status(**change):
    st = {"uptime_s": 10, "sets": {}, "views": {}, "world": {"age_s": 0.01}, "day": {"follows": "auto"},
          "engine": {"state": "live", "why": "", "for_s": 100.0, "starts": 1, "failures": 0, "stats": {"feed_age_ms": 5.0}, "problems": None}}
    for path, v in change.items():
        *up, leaf = path.split("__")
        d = st
        for k in up:
            d = d[k]
        d[leaf] = v
    return st


def test_the_settings_the_clock_moves_are_not_events():
    s = soak.Soak("", "", [], 1)
    s.status(status(sets={"sun.intensity": 20.0, "fog.sigma": 0.1}))
    s.status(status(sets={"sun.intensity": 19.0, "fog.sigma": 0.1}))
    s.status(status(sets={"sun.intensity": 18.0, "fog.sigma": 0.2}))
    s.status(status(sets={"sun.intensity": 5.0, "fog.sigma": 0.2}, day__follows=0.2))
    assert [e[1] for e in s.events if not e[1].startswith("engine")] == [
        'settings: {"fog.sigma": 0.1}', "daylight: auto", 'settings: {"fog.sigma": 0.2}', 'settings: {"sun.intensity": 5.0}', "daylight: 0.2"]


@pytest.mark.parametrize("change, age, feed", [
    ({}, 0.01, 5.0),
    ({"world__age_s": 31.0}, 31.0, 5.0),
    ({"world__age_s": None}, 100.0, 5.0),                                       # no message ever
    ({"engine__stats__feed_age_ms": -1.0}, 0.01, 100000.0),                     # the plug-in: nothing received yet
    ({"engine__stats": None}, 0.01, None),
    ({"engine__state": "starting", "world__age_s": 31.0}, None, None),          # nobody sees it yet
])
def test_the_age_of_the_animals_news_is_the_worst_of_the_minute(change, age, feed):
    import asyncio
    s = soak.Soak("", "http://127.0.0.1:1", [], 1)
    for st in (status(**change), status(engine__state=change.get("engine__state", "live"), engine__stats=None)):
        st["engine"] |= {"kind": "fake", "run": "a", "pid": 1}
        s.status(st)
    row = asyncio.run(s.row(1, False))
    assert (row["world"]["age_s"], row["engine"]["feed_age_ms_max"]) == (age, feed)
