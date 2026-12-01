"""The day's set (owner, 24 Nov): a headless bucket commissions n pictures, their clips and the transitions between
them; the screens take turns rotating them from the clock; a replay walks the set one change at a time. The generic
scheduler pieces (for_each, set_var index/length, reason output_list, native Jinja values) and the transition cache a
publish reads. A deployment's own live schedules are tested in deployments/<id>/tests (finsbury: test_live_rings.py)."""
import json
from datetime import datetime as real_datetime
from pathlib import Path

import pytest

import routes.scheduler as sch
import routes.scheduler_utils as su
from routes import transitions as tr
from routes.scheduler_queue import get_instruction_queue
from ring_kit import DEST, at, quiet, run   # noqa: F401  (quiet: autouse)


# --- the generic pieces ---------------------------------------------------------------------------------------------

def test_for_each_runs_its_block_per_item_in_order_with_item_and_place():
    ctx = {"vars": {"pics": ["a.jpg", "b.jpg", "c.jpg"]}}
    done = run([{"action": "for_each", "items": "pics", "as": "p", "index_as": "k", "instructions_block": [
        {"action": "publish", "source": "{{ k }}:{{ p }}"}, {"action": "wait", "duration": "{{ k * 10 }}s"}]}], ctx)
    assert [d.get("source") or d.get("duration") for d in done] == ["0:a.jpg", "0s", "1:b.jpg", "10s", "2:c.jpg", "20s"]


def test_for_each_takes_an_expression_and_nests():
    ctx = {"vars": {"n": 3, "start": 1}}
    done = run([{"action": "for_each", "items": "(range(start, n)|list) + (range(0, start)|list)", "as": "i",
                 "instructions_block": [{"action": "for_each", "items": "range(2)", "as": "j", "instructions_block": [
                     {"action": "publish", "source": "{{ i }}{{ j }}"}]}]}], ctx)
    assert [d["source"] for d in done] == ["10", "11", "20", "21", "00", "01"]


def test_for_each_rounds_keep_the_blocks_flags():
    q = get_instruction_queue(DEST)
    q.push_block([{"action": "for_each", "items": [1, 2], "instructions_block": [{"action": "log", "message": "x"}]}],
                 important=True, urgent=True)
    e = q.pop_next()
    sch.run_instruction(e["instruction"], {"vars": {}}, real_datetime.now(), [], DEST)
    assert len(q.queue) == 6 and all(x["important"] and x["urgent"] for x in q.queue)


def test_set_var_sets_one_element_and_cuts_a_list():
    ctx = {"vars": {"day_set": ["a", "b"]}}
    run([{"action": "set_var", "var": "day_set", "index": "3", "input": {"value": "d"}},
         {"action": "set_var", "var": "day_set", "index": "{{ 0 }}", "input": {"value": "A"}}], ctx)
    assert ctx["vars"]["day_set"] == ["A", "b", None, "d"]
    run([{"action": "set_var", "var": "day_set", "length": "2"}], ctx)
    assert ctx["vars"]["day_set"] == ["A", "b"]
    run([{"action": "set_var", "var": "day_sets", "index": "2026-11-24", "input": {"var_ref": "day_set"}}], ctx)
    assert ctx["vars"]["day_sets"] == {"2026-11-24": ["A", "b"]}
    run([{"action": "set_var", "var": "day_set", "index": "0", "input": {"value": "Z"}}], ctx)
    assert ctx["vars"]["day_sets"]["2026-11-24"] == ["A", "b"]      # a copy, not the same list


def test_reason_can_put_all_its_results_in_one_list(monkeypatch):
    import routes.openai
    monkeypatch.setattr(routes.openai, "openai_prompt", lambda **k: {"outputs": ["p1", "p2", "p3"]})
    ctx = {"vars": {}}
    run([{"action": "reason", "reasoner": "day_set", "output_list": "prompts", "text_input": "x"}], ctx)
    assert ctx["vars"]["prompts"] == ["p1", "p2", "p3"]
    monkeypatch.setattr(routes.openai, "openai_prompt", lambda **k: None)       # a failure keeps what it had
    run([{"action": "reason", "reasoner": "day_set", "output_list": "prompts", "text_input": "x"}], ctx)
    assert ctx["vars"]["prompts"] == ["p1", "p2", "p3"]


def test_jinja_value_keeps_a_list_a_list():
    assert su.jinja_value("{{ xs[1:] }}", {"vars": {"xs": [1, 2, 3]}}) == [2, 3]
    assert list(su.jinja_value("range(n)", {"vars": {"n": 2}})) == [0, 1]
    assert su.jinja_value("{{ nope( }}", {"vars": {}}) is None


# --- the transition cache -------------------------------------------------------------------------------------------

@pytest.fixture
def buckets(monkeypatch, tmp_path):
    import routes.bucketer
    import routes.publisher
    for mod in (routes.bucketer, routes.publisher):
        monkeypatch.setattr(mod, "bucket_path", lambda b: tmp_path / b)
    for b in ("set-bucket", "screen-a"):
        (tmp_path / b).mkdir()
    return tmp_path


def test_a_transition_made_ahead_is_kept_once_with_both_pictures(monkeypatch, buckets):
    a, b = buckets / "set-bucket" / "a.jpg", buckets / "set-bucket" / "b.jpg"
    a.write_bytes(b"a")
    b.write_bytes(b"b")
    drawn = []
    monkeypatch.setattr(tr, "write", lambda *x: {"full_prompt": "the tide comes in from the left", "idea": "tide"})
    monkeypatch.setattr(tr, "draw", lambda *x, **k: drawn.append(1) or ("worker.mp4", 0.1))
    monkeypatch.setattr(tr, "ease", lambda src, dst, deadline, timeout=None: Path(dst).write_bytes(b"mp4"))
    t = tr.commission(a, b)
    assert t["from"] == "set-bucket/a.jpg" and t["to"] == "set-bucket/b.jpg" and (buckets / "set-bucket" / t["file"]).exists()
    for p in (a, b):
        assert json.loads(p.with_suffix(".jpg.json").read_text())["transitions"][0]["file"] == t["file"]
    assert tr.commission(a, b)["file"] == t["file"] and len(drawn) == 1          # cached: not drawn again
    assert tr.records("set-bucket")["transitions"][0]["from_thumb"] == "/output/set-bucket/thumbnails/a.jpg.jpg"


def test_a_publish_plays_the_transition_for_its_pair_or_cross_fades(monkeypatch, buckets):
    import routes.clips
    made_ahead, screen = buckets / "set-bucket", buckets / "screen-a"
    for n in ("a.jpg", "b.jpg", "c.jpg"):
        (made_ahead / n).write_bytes(b"x")
    (made_ahead / "transitions").mkdir()
    (made_ahead / "transitions" / "ab.mp4").write_bytes(b"v")
    made = {"file": "transitions/ab.mp4", "url": "/output/set-bucket/transitions/ab.mp4", "from": "set-bucket/a.jpg", "to": "set-bucket/b.jpg"}
    (made_ahead / "b.jpg.json").write_text(json.dumps({"transitions": [made]}))
    # the screen shows its copy of a (it keeps a's origin)
    (screen / "a-copy.jpg").write_bytes(b"x")
    (screen / "a-copy.jpg.json").write_text(json.dumps({"origin": "set-bucket/a.jpg"}))
    monkeypatch.setattr(routes.clips, "published_still", lambda s: "a-copy.jpg")
    t = tr.cached("screen-a", made_ahead / "b.jpg", {})
    assert t["file"] == "transitions/ab.mp4" and t["at"] > 0
    assert tr.cached("screen-a", made_ahead / "c.jpg", {}) is None                  # no such pair: cross-fade
    monkeypatch.setattr(routes.clips, "published_still", lambda s: None)
    assert tr.cached("screen-a", made_ahead / "b.jpg", {}) is None                  # nothing showing


def test_a_published_picture_keeps_its_origin_and_drops_an_old_transition(monkeypatch, buckets):
    import routes.publisher as pub
    src = buckets / "set-bucket" / "b.jpg"
    src.write_bytes(b"x")
    tmp = buckets / "_inline" / "w.jpg"                                           # a generator's temp file: no origin
    tmp.parent.mkdir()
    tmp.write_bytes(b"x")
    assert "origin" not in pub._with_origin_and_transition(tmp, "screen-a", {"id": "screen-a"}, {}, True, False)
    (buckets / "set-bucket" / "bucket.json").write_text("{}")
    meta = pub._with_origin_and_transition(src, "screen-a", {"id": "screen-a"},
                                           {"prompt": "p", "transition": {"url": "old"}}, True, False)
    assert meta == {"prompt": "p", "origin": "set-bucket/b.jpg"}
    meta = pub._with_origin_and_transition(src, "screen-a", {"id": "screen-a"},
                                           {"origin": "set-bucket/z.jpg", "transition": {"url": "given"}}, False, False)
    assert meta["origin"] == "set-bucket/z.jpg" and meta["transition"] == {"url": "given"}


def test_a_copy_on_a_screen_remembers_its_original_and_the_screen_gets_the_transition(monkeypatch, tmp_path):
    import routes.bucketer as bk
    import routes.publisher as pub
    monkeypatch.setattr(bk, "BASE_OUTPUT", tmp_path)
    (tmp_path / "set-bucket").mkdir()
    (tmp_path / "screen-a").mkdir()
    src = tmp_path / "set-bucket" / "20261124-075037-abc.jpg"
    from PIL import Image
    Image.new("RGB", (64, 36)).save(src)
    (tmp_path / "set-bucket" / "20261124-075037-abc.jpg.json").write_text(json.dumps({"prompt": "p", "transition": {"url": "old"}}))
    copy = bk._append_to_bucket("screen-a", src, metadata={"prompt": "p", "origin": "set-bucket/20261124-075037-abc.jpg"})
    meta = json.loads(copy.with_suffix(".jpg.json").read_text())
    assert meta["origin"] == "set-bucket/20261124-075037-abc.jpg" and "transition" not in meta
    assert tr.origin(copy) == "set-bucket/20261124-075037-abc.jpg"
    side = copy.with_suffix(".jpg.json")
    assert pub._published_sidecar(side, {"origin": "x", "transition": {"url": "now"}})["transition"] == {"url": "now"}
    side.write_text(json.dumps({"prompt": "p", "transition": {"url": "old"}}))
    assert "transition" not in pub._published_sidecar(side, {"prompt": "p"})
