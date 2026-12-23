"""finsbury's live schedules (routes/scheduler/<id>.json on PC22, not in git): the ring's arithmetic, the replay, the
cloud's and the-beast's commissions. Moved here from tests/unit/test_day_ring.py (owner, 1 Dec: nothing in the code or
its generic tests names a screen). Each test skips where the screen has no live schedule (any machine but PC22)."""
import json
import os
from pathlib import Path

import pytest

import routes.scheduler_utils as su
from ring_kit import DEST, at, quiet, run   # noqa: F401  (quiet: autouse)

# SM_SCHEDULES_DIR: a copy to try a schedule change on before it goes live (as test_house_schedules.py beside it)
SCHEDULES = Path(os.environ.get("SM_SCHEDULES_DIR") or Path(__file__).resolve().parents[3] / "routes" / "scheduler")


def _stack(screen):
    p = SCHEDULES / f"{screen}.json"
    if not p.exists():
        pytest.skip(f"{screen} has no live schedule here")
    return json.loads(p.read_text())["schedule_stack"]


def _trigger(screen, pick):
    for layer in reversed(_stack(screen)):   # the top runs
        for t in layer["triggers"]:
            for sa in t.get("scheduled_actions", []) or [t]:
                blk = (sa.get("trigger_actions") or {}).get("instructions_block") or []
                if pick(t, blk):
                    return blk
    pytest.skip(f"{screen} has no such trigger yet")


def _rotation(screen):
    return _trigger(screen, lambda t, blk: any(x.get("var") == "_ring_slot" for x in blk))


def _shown(monkeypatch, screen, hh, mm, n=8, step=30):
    at(monkeypatch, hh, mm)
    ctx = {"vars": {"day_set": [f"p{i}" for i in range(n)], "ring_step_min": step, "ring_day_starts": "07:00",
                    "ring_screens": 2, "screen_layer": "art"}}
    run(_rotation(screen), ctx)
    return ctx["vars"]["_ring_slot"]


def test_the_screens_take_turns_and_never_show_the_same_picture(monkeypatch):
    north = [_shown(monkeypatch, "north-screen", h, m) for h in range(7, 24) for m in (0, 30)]
    south = [_shown(monkeypatch, "south-screen", h, m) for h in range(7, 24) for m in (0, 30)]
    assert north[:6] == [0, 0, 1, 1, 2, 2] and south[:6] == [3, 4, 4, 5, 5, 6]   # north on the hour, south on the half
    assert all(a != b for a, b in zip(north, south))
    changes = [i for i in range(1, len(north)) if (north[i], south[i]) != (north[i - 1], south[i - 1])]
    assert changes == list(range(1, len(north)))                                  # one screen changes each half hour


def test_the_step_is_one_setting(monkeypatch):
    assert [_shown(monkeypatch, "north-screen", 7, m, step=5) for m in (0, 5, 10, 15)] == [0, 0, 1, 1]


def test_the_ring_publishes_only_when_the_turn_comes(monkeypatch):
    at(monkeypatch, 8, 0)
    ctx = {"vars": {"day_set": [f"p{i}" for i in range(8)], "ring_step_min": 30, "ring_screens": 2}}
    assert [d["source"] for d in run(_rotation("north-screen"), ctx)] == ["p1"]
    at(monkeypatch, 8, 1)
    assert run(_rotation("north-screen"), ctx) == []
    ctx["vars"]["day_set"][2] = None                                              # a set still coming
    at(monkeypatch, 9, 0)
    assert run(_rotation("north-screen"), ctx) == []
    ctx["vars"]["day_set"][2] = "p2"
    at(monkeypatch, 9, 4)
    assert [d["source"] for d in run(_rotation("north-screen"), ctx)] == ["p2"]  # up as soon as it is made
    ctx["vars"]["screen_layer"] = "live"
    at(monkeypatch, 10, 0)
    assert run(_rotation("north-screen"), ctx) == []                              # live: the ring waits


def _on_screen(monkeypatch, tmp_path, name="start.jpg"):
    import routes.bucketer as bk
    import routes.publisher as pub
    (tmp_path / name).write_bytes(b"x")
    monkeypatch.setattr(pub, "get_published_info", lambda d: {"published": name, "meta": {}})
    monkeypatch.setattr(bk, "bucket_path", lambda d: tmp_path)
    return str(tmp_path / name)


def _replay(monkeypatch, tmp_path, screen, scope, showing="start.jpg"):
    """The screen's Replay_day block run as the loop runs it, thrown to `scope` while it shows `showing`:
    [(seconds in, picture, the publish)]."""
    at(monkeypatch, 15, 0)
    _on_screen(monkeypatch, tmp_path, showing)
    ctx = {"vars": {"day_set": [], "day_sets": {"2026-11-23": [f"p{i}" for i in range(8)]}, "ring_screens": 2},
           "_event": {"payload": {"day": "2026-11-23"}, "scope": scope}}
    done = run(_trigger(screen, lambda t, blk: t.get("value") == "Replay_day"), ctx, important=True)
    clock, out = 0, []
    for d in done:
        if d["action"] == "publish":
            out.append((clock, Path(d["source"]).name, d))
        else:
            clock += int(d["duration"].rstrip("s"))
    return out


# a replay step: the change's own length (_change_s; 15 s when the publish hands back none, as here) and a 1 s rest
# (owner, 1 Dec: "reduce the pause"; was 3 s)
STEP_S = 15 + 1


def test_a_room_replay_walks_each_screen_from_its_own_picture_and_stops_back_on_it(monkeypatch, tmp_path):
    """Owner, 30 Nov: each screen from wherever it is, through the day's other pictures, back to where it started, one
    change straight after another (its transition and a 1 s beat), no turns; so the two never show the same one."""
    steps = {}
    for screen, showing in (("north-screen", "p0"), ("south-screen", "p4")):
        *played, back = _replay(monkeypatch, tmp_path, screen, "drawing-room", showing)
        assert all(d["clips"] is False and d["transition"] is True for _, _, d in played)
        assert back[1] == showing and back[2]["transition"] is True and back[2].get("clips") is not False
        steps[screen] = [(t, p) for t, p, _ in played + [back]]
    k = {"north-screen": 0, "south-screen": 4}
    for screen, xs in steps.items():
        assert [p for _, p in xs] == [f"p{(k[screen] + i) % 8}" for i in range(1, 9)]
        assert [t for t, _ in xs] == [STEP_S * i for i in range(8)]
    assert all(a[1] != b[1] for a, b in zip(steps["north-screen"], steps["south-screen"]))


def test_a_replay_thrown_at_one_screen_walks_that_screen_alone_the_same_way(monkeypatch, tmp_path):
    out = _replay(monkeypatch, tmp_path, "south-screen", DEST, "p3")                 # this screen's own event button
    assert [p for _, p, _ in out] == ["p4", "p5", "p6", "p7", "p0", "p1", "p2", "p3"]
    assert [t for t, _, _ in out] == [STEP_S * i for i in range(8)]


def test_a_replay_from_a_picture_not_in_the_set_plays_it_all_then_puts_that_back(monkeypatch, tmp_path):
    out = _replay(monkeypatch, tmp_path, "north-screen", DEST)
    *played, back = out
    assert [p for _, p, _ in played] == [f"p{i}" for i in range(8)]
    assert back[1] == "start.jpg"


def test_a_replay_with_no_set_still_puts_back_the_picture(monkeypatch, tmp_path):
    at(monkeypatch, 15, 0)
    start = _on_screen(monkeypatch, tmp_path)
    ctx = {"vars": {"day_set": [], "day_sets": {}, "ring_screens": 2},
           "_event": {"payload": {"day": "2026-11-23"}, "scope": DEST}}
    done = run(_trigger("north-screen", lambda t, blk: t.get("value") == "Replay_day"), ctx, important=True)
    assert [d.get("source") for d in done if d["action"] == "publish"] == [start]


def _event_block(screen, value):
    for layer in reversed(_stack(screen)):   # the top runs
        for t in layer["triggers"]:
            if t.get("value") == value:
                return t["trigger_actions"]["instructions_block"]
    pytest.skip(f"{screen} has no {value} yet")


def _made_here(blk):
    if '"generate"' not in json.dumps(blk):
        pytest.skip("cloud's Commission_day only plans: the art studio makes the day (Make_day, 10 Dec)")


def test_the_cloud_makes_two_takes_and_chooses_them_as_a_set(monkeypatch):
    import routes.openai
    blk = _event_block("cloud", "Commission_day")
    _made_here(blk)
    seen = {}

    def llm(**k):
        if "two takes" in str(k.get("system_prompt")):
            seen["images"] = k.get("images")
            return {"outputs": ["1", "0", "1", "0", "1", "0", "1", "0"]}
        return {"outputs": [f"prompt {i}" for i in range(8)]}
    monkeypatch.setattr(routes.openai, "openai_prompt", llm)
    at(monkeypatch, 10, 10)                                                         # north is on p3, next p4
    ctx = {"vars": {"ring_n": 8, "ring_step_min": 30, "ring_screens": 2, "day_set": [f"old{i}" for i in range(8)],
                    "ring_buckets": ["north-screen", "south-screen"]}}
    takes = lambda ins, c: c["vars"].__setitem__(ins["output_var"], [ins["input"]["prompt"] + " A", ins["input"]["prompt"] + " B"])
    done = run([x for x in blk if x.get("action") != "export_var"], ctx, important=True, generate=takes)
    gens = [d for d in done if d["action"] == "generate"]
    assert [d["input"]["prompt"] for d in gens] == [f"prompt {i}" for i in (4, 5, 6, 7, 0, 1, 2, 3)]
    assert "batch=2" in gens[0]["additionalProperties"]
    assert [d["save_to"] for d in gens] == ["south-screen"] * 4 + ["north-screen"] * 4  # filed with its first screen
    assert seen["images"][:4] == ["prompt 0 A", "prompt 0 B", "prompt 1 A", "prompt 1 B"]      # in ring order
    assert ctx["vars"]["day_set"] == [f"prompt {i} {'B' if i % 2 == 0 else 'A'}" for i in range(8)]
    ahead = [(d["image"], d.get("to")) for d in done if d["action"] == "animate"]
    assert ("prompt 3 A", "prompt 4 B") in ahead and ahead[-1] == ("prompt 3 A", "prompt 4 B")  # wrap: back to start
    assert len([a for a in ahead if a[1]]) == 9


def test_the_beast_keeps_its_safety_check_and_tries_again(monkeypatch):
    import routes.openai
    blk = _event_block("the-beast", "Commission_day")
    verdicts = iter(["REJECT", "APPROVE"] + ["APPROVE"] * 8 + ["REJECT"] * 3)

    def llm(**k):
        if "compliance reviewer" in str(k.get("system_prompt")):
            return {"outputs": [next(verdicts), "90%", "ok"]}
        return {"outputs": ["2", "90%", "the clearest text"]}
    monkeypatch.setattr(routes.openai, "openai_prompt", llm)
    at(monkeypatch, 6, 0)
    ctx = {"vars": {"ring_n": 10, "ring_step_min": 30, "ring_screens": 1, "ring_day_starts": "08:00",
                    "day_set": [f"old{i}" for i in range(10)]}}
    n = iter(range(100))

    def batch(ins, c):
        b = next(n)
        c["vars"]["set_of_images"] = [f"b{b}-{k}" for k in range(4)]
    done = run(blk, ctx, important=True, generate=batch)
    gens = [d for d in done if d["action"] == "generate"]
    assert all("batch=4" in d["additionalProperties"] and d["refiner"] == "nous_values" for d in gens)
    assert len(gens) == 2 + 8 + 3                                                   # a retry; the last never passes
    day = ctx["vars"]["day_set"]
    assert day[0] == "b1-2" and day[1] == "b2-2" and day[9] == "old9"              # the chosen of a passing batch
    assert len([d for d in done if d["action"] == "animate" and d.get("to")]) == 11
    clips = [d["image"] for d in done if d["action"] == "animate" and not d.get("to")]
    assert clips[:2] == ["b1-2", "b2-2"] and clips[-1] == ""                    # a clip of each passing picture
    assert "unlike these recent" not in gens[0]["input"]["prompt"]                # nothing seen yet


def test_the_beast_feeds_back_its_recent_pictures(monkeypatch):
    blk = _event_block("the-beast", "Commission_day")
    gen = next(x for x in json.dumps(blk) and _walk(blk) if x.get("action") == "generate")
    ctx = {"vars": {"inspiration": "see through",
                    "beast_history": [{"refined_prompt": f"idea {k}"} for k in range(60)] + [{"prompt": "old, unrefined"}]}}
    # the prompt is only the words; the last 50 go to the refiner beside it (avoid_recent; owner, 1 Dec)
    assert su.process_instruction_jinja(gen, ctx, DEST)["input"]["prompt"] == "see through"
    assert gen["avoid_recent"] == 50 and gen["history_size"] == 50 and gen["history_var"] == "beast_history"


def _walk(block):
    for x in block:
        yield x
        yield from _walk(x.get("instructions_block") or [])


def test_the_beast_changes_every_half_hour_round_its_ten(monkeypatch):
    blk = _rotation("the-beast")
    slots = []
    for h, m in ((8, 0), (8, 30), (9, 0), (12, 59), (13, 0), (7, 59)):
        at(monkeypatch, h, m)
        ctx = {"vars": {"day_set": [f"p{i}" for i in range(10)], "ring_step_min": 30, "ring_screens": 1,
                        "ring_day_starts": "08:00"}}
        run(blk, ctx)
        slots.append(ctx["vars"]["_ring_slot"])
    assert slots == [0, 1, 2, 9, 0, 9]                                              # 300 minutes round, then again


def test_the_cloud_commissions_from_the_north_screens_next_turn(monkeypatch):
    blk = None
    for layer in _stack("cloud"):
        blk = next((t["trigger_actions"]["instructions_block"] for t in layer["triggers"]
                    if t.get("value") == "Commission_day"), blk)
    if not blk:
        pytest.skip("cloud has no Commission_day yet")
    _made_here(blk)
    import routes.openai
    monkeypatch.setattr(routes.openai, "openai_prompt", lambda **k: {"outputs": [f"prompt {i}" for i in range(8)]})
    at(monkeypatch, 10, 10)                                                         # north is on p3, next p4
    ctx = {"vars": {"ring_n": 8, "ring_step_min": 30, "ring_screens": 2, "day_set": [f"old{i}" for i in range(8)]}}
    short = {"vars": {"ring_n": 8, "day_set": ["x"]}}                              # a ring is n long from the start
    run([x for x in blk if x.get("action") == "set_var" and x.get("var") == "day_set" and "{{ i }}" not in str(x)], short)
    assert short["vars"]["day_set"][0] == "x" and len(short["vars"]["day_set"]) == 8
    done = run([x for x in blk if x.get("action") != "export_var"], ctx, important=True)
    gens = [d["input"]["prompt"] for d in done if d["action"] == "generate"]
    assert gens == [f"prompt {i}" for i in (4, 5, 6, 7, 0, 1, 2, 3)]
    assert ctx["vars"]["day_set"] == [f"old{i}" for i in range(8)]                 # nothing made: the old ones stay
