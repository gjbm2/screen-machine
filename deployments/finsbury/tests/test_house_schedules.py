"""finsbury: end-to-end scenarios on the house's LIVE schedules (routes/scheduler/<screen>.json, the top of each stack: the ring,
the replay, sleep / wake, user interaction, live layer, room mode, ...) in the simulated house of scheduler_sim.py.
Skipped where a screen has no live schedule (a fresh checkout).

The room: north and south (taking turns through the day's set, the ring), the cloud (which exports the set and the
ring's settings to the room) and, in another room, the-beast. The set has 8 pictures; the ring changes every 30 min
from 07:00, north on the hour, south on the half hour.

What a replay must do, and the tests that hold it to it (owner, 30 Nov: "turn each of the screens from wherever they
are through each of the other items today until they get back to where they started ... without any additional delays
... just run the animations one after the other (or with a short e.g. 3 s delay on each image) ... when each gets back
to wherever it started from, stop ... because they each start from different places, they don't show the same picture
at the same time ... not with engineered delays"):
  - each screen taking part walks forward from the picture it shows, round the whole set, and stops back on it; the
    first change at once, then each as soon as the last has played (its transition) and a STEP's beat
                                                                                     test_room_replay_*
  - both screens at once, never the same picture at the same moment               test_room_replay_*
  - every change plays its transition (the day's pairs, as the cloud commissions them)
                                                                                     test_every_change_*
  - the overlay (rendered: no {{ }}) on every screen taking part, over the first change; nothing waits for it
                                                                                     test_a_replay_opens_*
  - thrown at one screen (its display page): that screen alone, the same walk; the other keeps its ring
                                                                                     test_single_screen_replay_*
  - thrown again while replaying: ignored, and the end is still the original picture   test_a_second_replay_*
  - a Flask restart part-way: the screen is back on the ring's picture within a minute test_a_restart_*
  - pictures not made yet: skipped                                                   test_unmade_pictures_*
  - the ring's slot changing during it: the new picture goes up once it is done      test_the_ring_slot_*
  - another room's screen is never touched                                           (every room test)
And what happens when something else happens part-way (pinned as it is today):
  user interaction, the screen going live, sleep, an Alexa script, night time, a still with its clip.
"""
import json
import os
from datetime import datetime
from pathlib import Path

import pytest

from scheduler_sim import Sim

# SM_SCHEDULES_DIR: a copy to try a schedule change on before it goes live
SCHEDULES = Path(os.environ.get("SM_SCHEDULES_DIR") or Path(__file__).resolve().parents[3] / "routes" / "scheduler")
SCREENS = ("north-screen", "south-screen")
SET = [f"p{i}.jpg" for i in range(8)]
from routes.transitions import OUT_S, PLAY_S
DWELL = 1       # the replay's beat on each picture (owner, 1 Dec: "reduce the pause"; was 3 s)
STEP = round(PLAY_S + OUT_S + DWELL)   # a change plays its transition to its end and fades off it, then the beat
OV = 8          # the replay's overlay, shown over the first change


def solo_times(n):
    """When a replay changes a screen: at once, then one change every STEP."""
    return [STEP * k for k in range(n)]


def walk(start, n=8):
    """The pictures a screen showing p<start> walks through: the next, round the set, back to it."""
    return [f"p{(start + k) % n}.jpg" for k in range(1, n + 1)]


def live(screen):
    p = SCHEDULES / f"{screen}.json"
    if not p.exists():
        pytest.skip(f"{screen} has no live schedule here")
    return json.loads(p.read_text())["schedule_stack"][-1]


def live_vars(screen):
    """The screen's own saved variables (the top context of its live state)."""
    return json.loads((SCHEDULES / f"{screen}.json").read_text())["context_stack"][-1].get("vars", {})


def house(monkeypatch, tmp_path, start, day_set=SET, day="2026-11-25"):
    sim = Sim(monkeypatch, tmp_path, start, {"north-screen": ["drawing-room", "home"], "south-screen": ["drawing-room", "home"],
                                             "cloud": ["drawing-room"], "the-beast": ["work"]})
    sim.install("cloud", {"triggers": []})
    for var, value in (("day_set", day_set), ("day_sets", {day: day_set}), ("ring_step_min", 30),
                       ("day_themes", {day: "Today's art theme is 'Intricate Webs.' Drawing on St. Catherine's Day. More words here."}),
                       ("ring_day_starts", "07:00"), ("ring_screens", 2)):
        sim.export("cloud", var, value, "drawing-room")
    pics = [p for p in day_set if p]
    sim.made = {(a, b) for a, b in zip(pics, pics[1:] + pics[:1])}                # the cloud's commissions: each to the next
    for s in SCREENS:
        sim.install(s, live(s), vars={"screen_layer": "art"})
    sim.install("the-beast", {"triggers": [{"type": "event", "value": "Replay_day", "trigger_actions": {
        "important": True, "instructions_block": [{"action": "publish", "source": "beast-replayed"}]}}]})
    return sim


def changes(sim, screen, since):
    return [(round(t - since), n) for t, n in sim.shown(screen, since=since)]


def settle(sim):
    """Let the ring put up each screen's picture for now (its first minute)."""
    sim.run(seconds=70)
    return sim.clock.t


# --- the ring itself ------------------------------------------------------------------------------------------------

def test_the_ring_changes_north_on_the_hour_and_south_on_the_half(monkeypatch, tmp_path):
    sim = house(monkeypatch, tmp_path, datetime(2026, 11, 25, 15, 0, 10))
    sim.run(minutes=61)
    assert [n for _, n in sim.shown("north-screen")] == ["p0.jpg", "p1.jpg"]       # 15:00 slot 0, 16:00 slot 1
    assert [n for _, n in sim.shown("south-screen")] == ["p3.jpg", "p4.jpg"]       # 15:00 slot 3, 15:30 slot 4
    assert 3550 < sim.shown("north-screen")[1][0] < 3600 + 70
    assert 1750 < sim.shown("south-screen")[1][0] < 1800 + 70


# --- a replay for the room (Alexa) ----------------------------------------------------------------------------------

def test_room_replay_walks_each_screen_from_its_own_picture_round_the_set_and_stops_back_on_it(monkeypatch, tmp_path):
    sim = house(monkeypatch, tmp_path, datetime(2026, 11, 25, 15, 5, 0))
    t0 = settle(sim)
    start = {s: sim.shown(s)[-1][1] for s in SCREENS}
    assert start == {"north-screen": "p0.jpg", "south-screen": "p3.jpg"}           # the ring's 15:00 pictures
    sim.throw("drawing-room", "Replay_day", payload={"day": "2026-11-25"})
    sim.run(minutes=6)
    north, south = changes(sim, "north-screen", t0), changes(sim, "south-screen", t0)
    assert [n for _, n in north] == walk(0) and [n for _, n in south] == walk(3), "each from its own, back to it"
    for xs in (north, south):
        assert [t - xs[0][0] for t, _ in xs] == pytest.approx(solo_times(8), abs=2), "one after the other, no turns"
    assert north[0][0] <= 2 and south[0][0] <= 2, "both at once"
    assert sim.shown("the-beast") == [], "another room is never touched"
    sim.run(minutes=10)                                                           # nothing more until the ring's slot
    assert changes(sim, "north-screen", t0) == north and changes(sim, "south-screen", t0) == south


def test_each_change_waits_for_its_own_transition_however_long(monkeypatch, tmp_path):
    """Owner, 30 Nov: "it's not necessarily 18 s per switch; some transitions are longer, some shorter ... the transition
    should run, then a short dwell, then the next transition"."""
    sim = house(monkeypatch, tmp_path, datetime(2026, 11, 25, 15, 5, 0))
    lengths = [9, 22, 15, 6, 30, 12, 18, 10]                                     # p_i -> p_i+1
    sim.lengths = {(f"p{i}.jpg", f"p{(i + 1) % 8}.jpg"): float(x) for i, x in enumerate(lengths)}
    t0 = settle(sim)
    sim.throw("north-screen", "Replay_day")
    sim.run(minutes=6)
    north = changes(sim, "north-screen", t0)
    gaps = [b - a for (a, _), (b, _) in zip(north, north[1:])]
    assert gaps == pytest.approx([x + OUT_S + DWELL for x in lengths[:7]], abs=1.5)


def test_room_replay_never_shows_the_same_picture_on_both_screens_at_once(monkeypatch, tmp_path):
    sim = house(monkeypatch, tmp_path, datetime(2026, 11, 25, 15, 5, 0))
    t0 = settle(sim)
    sim.throw("drawing-room", "Replay_day", payload={"day": "2026-11-25"})
    sim.run(minutes=4)
    for t in range(int(t0), int(t0) + 240):
        now = [next((n for at, n in reversed(sim.shown(s)) if at <= t), None) for s in SCREENS]
        assert now[0] != now[1], f"both on {now[0]} at {t - t0:.0f} s"


def test_every_change_of_a_room_replay_plays_its_transition(monkeypatch, tmp_path):
    """27 Nov: "NO TRANSITIONS WERE SHOWN AT ALL". Each screen walks the day's neighbour pairs the cloud commissions,
    so every change after its opening (and before the put-back) is one that was made."""
    sim = house(monkeypatch, tmp_path, datetime(2026, 11, 25, 15, 5, 0))
    t0 = settle(sim)
    sim.throw("drawing-room", "Replay_day", payload={"day": "2026-11-25"})
    sim.run(minutes=4)
    for s in SCREENS:
        played = sim.played(s, since=t0)
        assert len(played) == 8 and all(tr for _, _, tr in played), f"{s}: a change without its transition: {played}"
        assert sorted(tr for _, _, tr in played) == sorted(sim.made), f"{s}: every pair of the day once"


def test_every_change_of_a_single_screen_replay_plays_its_transition(monkeypatch, tmp_path):
    sim = house(monkeypatch, tmp_path, datetime(2026, 11, 25, 15, 5, 0))
    t0 = settle(sim)
    sim.throw("north-screen", "Replay_day")
    sim.run(minutes=4)
    played = sim.played("north-screen", since=t0)
    assert len(played) == 8 and all(tr for _, _, tr in played), played


def test_room_replay_publishes_with_transitions_and_without_clips_then_the_start_with_its_clip(monkeypatch, tmp_path):
    sim = house(monkeypatch, tmp_path, datetime(2026, 11, 25, 15, 5, 0))
    settle(sim)
    n0 = len(sim.published["north-screen"])
    sim.throw("drawing-room", "Replay_day", payload={"day": "2026-11-25"})
    sim.run(minutes=6)
    kws = [p.kw for p in sim.published["north-screen"][n0:]]
    assert all(k.get("transition") and k.get("clips") is False for k in kws[:-1])
    assert kws[-1].get("transition") and kws[-1].get("clips") is not False, "the put-back brings its clip"


# --- a replay for one screen (its display page) ---------------------------------------------------------------------

def test_single_screen_replay_plays_the_whole_set_there_and_the_other_keeps_its_ring(monkeypatch, tmp_path):
    sim = house(monkeypatch, tmp_path, datetime(2026, 11, 25, 15, 27, 0))
    t0 = settle(sim)
    start = sim.shown("north-screen")[-1][1]
    sim.throw("north-screen", "Replay_day")                                       # no day: today
    sim.run(minutes=6)
    north = changes(sim, "north-screen", t0)
    assert start == "p0.jpg" and [n for _, n in north] == walk(0)
    assert [t - north[0][0] for t, _ in north] == pytest.approx(solo_times(8), abs=2)
    assert [n for _, n in changes(sim, "south-screen", t0)] == ["p4.jpg"], "south changed at 15:30 as usual"


# --- well-behaved at the edges --------------------------------------------------------------------------------------

def test_a_second_replay_while_one_runs_is_ignored_and_the_end_is_still_the_original(monkeypatch, tmp_path):
    sim = house(monkeypatch, tmp_path, datetime(2026, 11, 25, 15, 5, 0))
    t0 = settle(sim)
    start = sim.shown("north-screen")[-1][1]
    sim.throw("north-screen", "Replay_day")
    sim.run(seconds=60)
    sim.throw("north-screen", "Replay_day")                                       # pressed again
    sim.throw("drawing-room", "Replay_day")                                       # and Alexa, for the room
    sim.run(minutes=8)
    north = [n for _, n in changes(sim, "north-screen", t0)]
    assert north == walk(0) and north[-1] == start


def test_a_restart_part_way_puts_the_ring_picture_back_within_a_minute(monkeypatch, tmp_path):
    sim = house(monkeypatch, tmp_path, datetime(2026, 11, 25, 15, 5, 0))
    t0 = settle(sim)
    ring_picture = sim.shown("north-screen")[-1][1]
    sim.throw("north-screen", "Replay_day")
    sim.run(seconds=60)
    assert sim.shown("north-screen")[-1][1] != ring_picture
    sim.restart("north-screen")                                                   # Flask restarts: the queue is gone
    sim.run(seconds=90)
    assert sim.shown("north-screen")[-1][1] == ring_picture
    assert sim.shown("north-screen")[-1][0] - (t0 + 60) <= 75
    sim.throw("north-screen", "Replay_day")                                       # and the next replay isn't blocked
    sim.run(seconds=5)
    assert sim.shown("north-screen")[-1][1] == "p1.jpg"


def test_unmade_pictures_are_skipped(monkeypatch, tmp_path):
    sim = house(monkeypatch, tmp_path, datetime(2026, 11, 25, 15, 5, 0),
                day_set=["p0.jpg", None, "p2.jpg", None, "p4.jpg", "p5.jpg", None, "p7.jpg"])
    t0 = settle(sim)
    sim.throw("north-screen", "Replay_day")
    sim.run(minutes=5)
    shown = [n for _, n in changes(sim, "north-screen", t0)]
    assert "None" not in shown and None not in shown
    assert shown == ["p2.jpg", "p4.jpg", "p5.jpg", "p7.jpg", "p0.jpg"]


def test_the_ring_slot_changing_during_a_replay_goes_up_once_it_is_done(monkeypatch, tmp_path):
    sim = house(monkeypatch, tmp_path, datetime(2026, 11, 25, 15, 57, 0))        # north's 16:00 change is due
    t0 = settle(sim)
    sim.throw("north-screen", "Replay_day")
    sim.run(minutes=8)
    north = [n for _, n in changes(sim, "north-screen", t0)]
    assert north[:8] == walk(0), "back on the picture it started on"
    assert north[8:] == ["p1.jpg"], "then the ring's 16:00 picture, once"


def test_a_replay_of_a_day_that_has_no_set_changes_nothing(monkeypatch, tmp_path):
    sim = house(monkeypatch, tmp_path, datetime(2026, 11, 25, 15, 5, 0))
    t0 = settle(sim)
    sim.export("cloud", "day_set", [], "drawing-room")
    sim.throw("north-screen", "Replay_day", payload={"day": "2026-01-01"})
    sim.run(minutes=2)
    assert [n for _, n in changes(sim, "north-screen", t0)] in ([], ["p0.jpg"])   # at most the start put back


# --- something else happening part-way (pinned) ---------------------------------------------------------------------

@pytest.mark.parametrize("event, payload, pause", [
    ("sleep", None, 0),                                           # Alexa: screens off (urgent: done at once)
    ("_screen_layer", {"layer": "live"}, 0),                      # the screen goes live (important: noted after)
    ("Generate", None, 0),                                        # a normal event: dropped while it runs
    ("_user_interacting", {"action": "tap", "wait": "2m"}, 120),  # someone at the display page's controls: it holds
])
def test_a_replay_keeps_its_pace_through_other_events_and_holds_while_someone_is_at_the_controls(
        monkeypatch, tmp_path, event, payload, pause):
    """Whatever else arrives part-way, the replay walks on at its pace and ends on the picture it started on; an
    interaction holds it for the interaction's own wait, then it carries on where it was."""
    sim = house(monkeypatch, tmp_path, datetime(2026, 11, 25, 15, 5, 0))
    t0 = settle(sim)
    start = sim.shown("north-screen")[-1][1]
    sim.throw("north-screen", "Replay_day")
    sim.run(seconds=70)                                                           # between two changes
    sim.throw("north-screen", event, payload=payload)
    sim.run(minutes=7)
    north = changes(sim, "north-screen", t0)
    assert [n for _, n in north] == walk(0) and start == "p0.jpg"
    expected = [t + (pause if t > 70 else 0) for t in solo_times(8)]
    assert [t - north[0][0] for t, _ in north] == pytest.approx(expected, abs=3)


def test_pinned_an_alexa_script_loaded_part_way_runs_on_top_and_the_replay_still_ends_where_it_started(monkeypatch, tmp_path):
    sim = house(monkeypatch, tmp_path, datetime(2026, 11, 25, 15, 5, 0))
    t0 = settle(sim)
    start = sim.shown("north-screen")[-1][1]
    sim.throw("north-screen", "Replay_day")
    sim.run(seconds=60)
    sim.load("north-screen", {"triggers": [{"type": "event", "value": "Done", "trigger_actions": {
        "important": True, "instructions_block": [{"action": "unload"}]}}]})
    sim.run(minutes=5)
    assert [n for _, n in changes(sim, "north-screen", t0)][-1] == start
    sim.throw("north-screen", "Done")
    sim.run(seconds=10)
    assert len(sim.stack("north-screen")) == 1


def test_a_replay_at_night_outside_the_rings_hours_still_ends_where_it_started(monkeypatch, tmp_path):
    sim = house(monkeypatch, tmp_path, datetime(2026, 11, 25, 2, 0, 0))
    sim.shows("north-screen", "night.jpg")
    sim.throw("north-screen", "Replay_day")
    sim.run(minutes=5)
    shown = [n for _, n in sim.shown("north-screen")]
    assert shown[0] == "p0.jpg" and shown[-1] == "night.jpg"


def test_a_replay_over_a_still_with_its_clip_puts_back_the_still(monkeypatch, tmp_path):
    sim = house(monkeypatch, tmp_path, datetime(2026, 11, 25, 15, 5, 0))
    settle(sim)
    sim.shows("north-screen", "pic.jpg")
    sim.shows("north-screen", "pic-clip.mp4", meta={"still": "pic.jpg"})      # its clip went up just after it
    sim.throw("north-screen", "Replay_day")
    sim.run(minutes=5)
    assert sim.shown("north-screen")[-1][1] == "pic.jpg"


def test_the_beasts_daily_commission_starts_at_six_though_its_ring_ticks_that_minute(monkeypatch, tmp_path):
    """25 Nov: the 06:00 throw and the every-minute ring were due in one tick; the commission was dropped and the-beast
    made no pictures (or transitions) that day."""
    beast = live("the-beast")
    sim = Sim(monkeypatch, tmp_path, datetime(2026, 11, 25, 5, 59, 30), {"the-beast": ["work"]})
    ring = {k: v for k, v in live_vars("the-beast").items() if k.startswith("ring_")}
    sim.install("the-beast", beast, vars={**ring, "ring_n": 1})          # one picture: it starts, that's the point
    sim.run(minutes=2)
    assert any(d == "the-beast" and a == "generate" for _, d, a, _ in sim.actions), "the day's set was commissioned"



def test_a_replay_opens_with_an_overlay_saying_what_we_are_about_to_see(monkeypatch, tmp_path):
    """The card as the real overlay handler renders it and sends it to the screens (27 Nov: the screens showed the
    template, {{ }} and all, because the handler's renderer had no now()). Since 15 Dec it is a card of its own
    (overlay_replay.html.j2): the day, its theme, how many pictures, where and how long, as fields."""
    sim = house(monkeypatch, tmp_path, datetime(2026, 11, 25, 15, 5, 0))
    t0 = settle(sim)
    sim.throw("drawing-room", "Replay_day", payload={"day": "2026-11-25"})
    sim.run(seconds=10)
    sent = [(t - t0, d, ins) for t, d, a, ins in sim.actions if a == "overlay"]
    assert {d for _, d, _ in sent} == {"north-screen", "south-screen"}, "on each screen taking part"
    assert all(t <= 2 and ins["duration_ms"] == OV * 1000 for t, _, ins in sent), "at once, for the overlay's time"
    assert all(changes(sim, s, t0)[0][0] <= 2 for s in SCREENS), "the first change doesn't wait for it"
    for _, _, ins in sent:
        assert ins["html"] == "overlay_replay.html.j2"
        for k, v in ins["fields"].items():
            assert not any(m in str(v) for m in ("{{", "}}", "{%", "%}")), f"template code on a screen: {k}: {v}"
    f = sent[0][2]["fields"]
    mins = round(8 * STEP / 60)                               # the overlay estimates a change and its beat a picture
    assert (f["DAY"], f["TODAY"], f["PICTURES"], f["WHERE"]) == ("2026-11-25", "1", "8", "both screens")
    assert f["THEME"].startswith("Today's art theme is 'Intricate Webs.'") and f["MINUTES"] == f"about {mins} minutes"
    assert sent[0][2]["text"] == f"Replaying today: 8 pictures on both screens, about {mins} minutes."
    sim.run(minutes=6)                                        # the room's replay is over
    sim.throw("north-screen", "Replay_day")
    sim.run(seconds=10)
    solo = [ins["fields"] for _, d, a, ins in sim.actions if a == "overlay" and d == "north-screen"][-1]
    assert solo["WHERE"] == "this screen"


def test_a_replay_of_another_day_says_the_days_theme(monkeypatch, tmp_path):
    sim = house(monkeypatch, tmp_path, datetime(2026, 11, 26, 15, 5, 0))
    settle(sim)
    sim.throw("drawing-room", "Replay_day", payload={"day": "2026-11-25"})
    sim.run(seconds=10)
    f = [ins["fields"] for _, d, a, ins in sim.actions if a == "overlay"][0]
    assert (f["DAY"], f["TODAY"]) == ("2026-11-25", ""), f
    assert f["THEME"].startswith("Today's art theme is 'Intricate Webs.'"), f


def test_a_replay_after_midnight_before_the_days_art_is_made_still_says_the_theme(monkeypatch, tmp_path):
    """Owner, 16 Dec 00:06: 'replay today' played the current pictures (yesterday's: the day's art is made at 03:00)
    but the card had no title or insight. The pictures fell back to the current set and the theme did not."""
    sim = house(monkeypatch, tmp_path, datetime(2026, 11, 26, 0, 6, 0))
    settle(sim)
    sim.throw("drawing-room", "Replay_day")
    sim.run(seconds=10)
    f = [ins["fields"] for _, d, a, ins in sim.actions if a == "overlay"][0]
    assert (f["DAY"], f["TODAY"], f["PICTURES"]) == ("2026-11-26", "1", "8"), f
    assert f["THEME"].startswith("Today's art theme is 'Intricate Webs.'"), f
