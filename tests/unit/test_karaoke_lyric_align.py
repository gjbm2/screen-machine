"""tools/karaoke/lyric_align.py: the careful pass's alignment (the priced gap, the limits on where a line may start,
what was heard as evidence, anchors). Synthetic "model output": no GPU, no model. Its accuracy on real singing is
measured by tools/karaoke/evals/align_eval.py against hand-labelled songs."""
import importlib.util

import numpy as np
import pytest

import smconfig


def _load(name: str):
    spec = importlib.util.spec_from_file_location(f"karaoke_{name}", smconfig.REPO_ROOT / "tools" / "karaoke" / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


la = _load("lyric_align")

FPS = 50
SPF = 1.0 / FPS
DICT = {"-": 0, **{ch: i + 1 for i, ch in enumerate("abcdefghijklmnopqrstuvwxyz'")}}
V = len(DICT)


def song(seconds: float, sung: list[tuple], seed: int = 0, letter_s: float = 0.08) -> np.ndarray:
    """A model's log-probabilities for ``seconds`` of audio in which each (start, text, clarity) is sung: every letter
    of the text gets one frame, ``letter_s`` apart, where it has probability ``clarity`` (the rest shared by the
    blank and a little noise); between letters the blank has nearly everything. A fourth item True: singing the
    model can't parse (a choir, a held note): between that text's letters the blank has only a tenth, and the
    rest is spread over letters at random."""
    rng = np.random.default_rng(seed)
    T = int(seconds * FPS)
    p = np.full((T, V), 0.02 / (V - 1))
    p[:, 0] = 0.98
    p += rng.uniform(0, 0.002, size=p.shape)
    for start, text, clarity, *more in sung:
        f = int(start * FPS)
        letters = "".join(la.word_of(w) for w in text.split())
        if more and more[0]:
            a, b = f, min(T, f + len(letters) * int(letter_s * FPS))
            p[a:b, 1:] = 0.9 * rng.dirichlet(np.full(V - 1, 0.3), size=b - a)
            p[a:b, 0] = 0.1
        for ch in letters:
            if f >= T:
                break
            p[f] = (1 - clarity) / (V - 1)
            p[f, DICT[ch]] = clarity
            f += int(letter_s * FPS)
    p /= p.sum(axis=1, keepdims=True)
    return np.log(p).astype(np.float32)


def starts(rows) -> list:
    return [la.line_start(r) for r in rows]


# ---------------------------------------------------------------- one path over the song
def test_each_word_lands_where_it_is_sung():
    logp = song(20, [(2.0, "hello there", 0.9), (8.0, "my old friend", 0.9)])
    rows, total = la.align(logp, ["hello there", "my old friend"], DICT, SPF)
    assert starts(rows) == pytest.approx([2.0, 8.0], abs=0.03)
    assert rows[0][1]["t0"] == pytest.approx(2.0 + 5 * 0.08, abs=0.03)       # "there" after hello's five letters
    assert rows[1][2]["t1"] == pytest.approx(8.0 + 10 * 0.08 + SPF, abs=0.03)    # the frame after its last letter
    assert all(w["score"] > -0.5 for r in rows for w in r) and total < 0


def test_a_token_without_letters_gets_none_and_a_line_without_any_is_none():
    logp = song(10, [(2.0, "hello there", 0.9)])
    rows, _ = la.align(logp, ["hello — there", "(2)"], DICT, SPF)
    assert rows[0][1] is None and rows[0][0] and rows[0][2] and rows[1] is None


def test_more_letters_than_frames_cannot_fit():
    assert la.align(song(0.2, []), ["a very long line of words"], DICT, SPF) == (None, None)


def test_an_ad_lib_between_two_lines_is_left_to_the_gap():
    logp = song(20, [(2.0, "hello there", 0.9), (6.0, "oh yeah baby come on", 0.9), (12.0, "my old friend", 0.9)])
    rows, _ = la.align(logp, ["hello there", "my old friend"], DICT, SPF)
    assert starts(rows) == pytest.approx([2.0, 12.0], abs=0.03)


def test_the_free_star_squeezes_a_poorly_heard_chorus_and_the_priced_gap_does_not():
    """Three repeats of a line, the middle one sung where the model can't make much out (the careful pass until 3
    Dec: 10% of the benchmark's lines 5-48 s out, in repeated sections). With the free star, leaving that singing
    unexplained costs nothing and laying a line across it costs every frame, so the line is squeezed into a few
    frames somewhere else."""
    line = "find that fire find that fire"
    logp = song(40, [(5.0, line, 0.9), (15.0, line, 0.25, True), (25.0, line, 0.9)], letter_s=0.12)
    free, _ = la.align(logp, [line] * 3, DICT, SPF, price=None)
    priced, _ = la.align(logp, [line] * 3, DICT, SPF)
    assert starts(priced) == pytest.approx([5.0, 15.0, 25.0], abs=0.05)
    assert abs(starts(free)[1] - 15.0) > 2.0 or la.line_end(free[1]) - starts(free)[1] < 1.0


# ---------------------------------------------------------------- limits and evidence
def test_a_line_starts_inside_its_limits_and_the_lines_between_stay_between():
    line = "la la la la"
    logp = song(40, [(5.0, line, 0.9), (15.0, line, 0.9), (25.0, line, 0.9), (35.0, "the end", 0.9)])
    texts = [line, line, "the end"]                      # one repeat fewer in the lyrics than is sung
    held, _ = la.align(logp, texts, DICT, SPF, start_lo=[None, 24.0, None], start_hi=[None, 26.0, None])
    assert starts(held)[1] == pytest.approx(25.0, abs=0.05) and starts(held)[0] < 24.0
    assert starts(held)[2] == pytest.approx(35.0, abs=0.05)
    assert la.align(logp, texts, DICT, SPF, start_lo=[30.0, None, None], start_hi=[None, 26.0, None]) == (None, None)


def test_where_a_line_was_heard_decides_when_the_model_cannot_and_not_when_it_can():
    quiet = song(40, [(5.0, "first line here", 0.9), (30.0, "last line here", 0.9)])
    texts = ["first line here", "somebody sings this", "last line here"]
    rows, _ = la.align(quiet, texts, DICT, SPF, near=[None, (18.0, 20.0), None])
    assert 18.0 - la.HEARD_TOL_S - 0.1 <= starts(rows)[1] and la.line_end(rows[1]) <= 20.0 + la.HEARD_TOL_S + 0.1
    clear = song(40, [(5.0, "first line here", 0.9), (12.0, "somebody sings this", 0.9), (30.0, "last line here", 0.9)])
    rows, _ = la.align(clear, texts, DICT, SPF, near=[None, (22.0, 24.0), None])
    assert starts(rows)[1] == pytest.approx(12.0, abs=0.05)                      # made out clearly: the model wins


# ---------------------------------------------------------------- what was heard
def test_heard_starts_match_in_order_and_allow_for_unheard_first_words():
    heard = [{"w": "Hello,", "t0": 2.0, "t1": 2.3}, {"w": "there", "t0": 2.4, "t1": 2.8},
             {"w": "old", "t0": 8.5, "t1": 8.8}, {"w": "friend.", "t0": 8.9, "t1": 9.4}]
    texts = ["hello there", "nobody heard this", "my old friend"]
    assert la.heard_starts(texts, heard) == [2.0, None, pytest.approx(8.5 - la.WORD_S)]
    assert la.heard_spans(texts, heard) == [(2.0, 2.8), None, (pytest.approx(8.5 - la.WORD_S), 9.4)]
    assert la.heard_spans(["hello there my friend"], heard[:1]) == [(2.0, pytest.approx(2.3 + 3 * la.WORD_S))]
    assert la.heard_starts(["hello"], []) == [None]


def _heard(at: float, text: str, step: float = 0.4) -> list[dict]:
    return [{"w": w, "t0": round(at + k * step, 2), "t1": round(at + k * step + 0.3, 2)} for k, w in enumerate(text.split())]


def test_fuse_keeps_agreed_lines_and_moves_a_drifted_one_to_where_it_was_heard():
    """The verse lines are made out and heard in the same place: anchors. The last line is sung where the model
    can't make it out; alone, the alignment leaves it wherever the letters cost least, and what was heard between
    the anchors puts it right."""
    sung = [(4.0, "walking down the road", 0.9), (10.0, "looking for a sign", 0.9), (20.0, "whoa oh oh oh", 0.03),
            (30.0, "and then it ends", 0.9)]
    texts = [s[1] for s in sung]
    logp = song(40, sung, seed=3)
    heard = [w for at, text, _ in sung for w in _heard(at, text)]
    info: dict = {}
    rows = la.fuse(logp, texts, DICT, SPF, heard, info=info)
    assert starts(rows) == pytest.approx([4.0, 10.0, 20.0, 30.0], abs=la.HEARD_TOL_S + 0.1)
    assert la.line_end(rows[2]) < 23.0                              # the whole line, not its first letter alone
    assert starts(rows)[0] == pytest.approx(4.0, abs=0.05) and info["anchors"] >= 3


def test_fuse_is_not_led_to_another_repeat_by_what_was_heard():
    """Whisper missed the second chorus, so one of the lyrics' choruses is matched to another repeat's words, 10 s
    out. The model hears all three: the alignment stands, and the lines between the anchors are only matched to
    what was heard between them."""
    chorus = "take me to the river"
    sung = [(3.0, "opening words of the song", 0.9), (10.0, chorus, 0.9), (20.0, chorus, 0.9), (30.0, chorus, 0.9),
            (40.0, "closing words to finish", 0.9)]
    texts = [s[1] for s in sung]
    logp = song(50, sung, seed=5)
    heard = [w for at, text, _ in (sung[0], sung[1], sung[3], sung[4]) for w in _heard(at, text)]
    assert abs(la.heard_starts(texts, heard)[2] - 20.0) > 5.0                    # the wrong repeat
    rows = la.fuse(logp, texts, DICT, SPF, heard)
    assert starts(rows) == pytest.approx([3.0, 10.0, 20.0, 30.0, 40.0], abs=0.05)


def test_fuse_without_anything_heard_is_the_alignment_alone():
    logp = song(20, [(2.0, "hello there", 0.9), (8.0, "my old friend", 0.9)])
    texts = ["hello there", "my old friend"]
    assert la.fuse(logp, texts, DICT, SPF, None) == la.align(logp, texts, DICT, SPF)[0]
    assert la.fuse(song(0.2, []), ["a very long line of words"], DICT, SPF, None) == [None]


# ---------------------------------------------------------------- a repeat the lyrics leave out
VERSE = ["baa baa black sheep have you any wool", "yes sir yes sir three bags full",
         "one for the master and one for the dame"]


def _verse(at: float, clarity: float = 0.9) -> list[tuple]:
    return [(at + 5.0 * k, text, clarity) for k, text in enumerate(VERSE)]


def test_a_repeat_the_lyrics_leave_out_is_written_in_where_it_is_sung():
    """(3 Dec, Baa Baa Black Sheep: the upload has the verse once, the record sings it twice; whichever verse the
    lines went to, the other had no words on the screen.)"""
    texts = ["this is how the song begins", *VERSE, "and this is how it ends"]
    sung = [(2.0, texts[0], 0.9), *_verse(10.0), *_verse(40.0), (60.0, texts[4], 0.9)]
    logp = song(70, sung, seed=7)
    heard = [w for at, text, _ in sung for w in _heard(at, text)]
    info: dict = {}
    t2, rows, repeat = la.fuse_with_repeats(logp, texts, DICT, SPF, heard, other=heard, info=info)
    assert t2 == [texts[0], *VERSE, *VERSE, texts[4]] and info["repeats"] == 3
    assert sum(repeat) == 3 and repeat[0] is False and repeat[-1] is False
    assert starts(rows) == pytest.approx([2.0, 10.0, 15.0, 20.0, 40.0, 45.0, 50.0, 60.0], abs=0.6)
    # the plain alignment had left one verse without lines: that stretch is what was found
    plain = la.fuse(logp, texts, DICT, SPF, heard)
    found = la.left_out_repeats(texts, plain, heard, heard)
    assert len(found) == 1 and found[0]["lines"] == [1, 2, 3] and found[0]["confirmed"]
    assert la.with_repeats(texts, [(1.0, 2.0)] * 5, found)[1].count(None) == 3      # no other opinion on a copy


def test_nothing_is_written_in_for_talk_or_for_a_repeat_nobody_sings():
    texts = ["this is how the song begins", *VERSE, "and this is how it ends"]
    sung = [(2.0, texts[0], 0.9), *_verse(10.0), (60.0, texts[4], 0.9)]
    logp = song(70, sung, seed=7)
    heard = [w for at, text, _ in sung for w in _heard(at, text)]
    talk = _heard(35.0, "thank you so much everybody you have been a wonderful crowd tonight")
    out = la.fuse_with_repeats(logp, texts, DICT, SPF, sorted(heard + talk, key=lambda w: w["t0"]), other=heard)
    assert out[0] == texts and not any(out[2])                    # words the lyrics haven't: not a repeat
    # Whisper makes the verse up over an instrumental (nothing is sung at 40 s, and the lead hearing hasn't it): the
    # model can't make the copied lines out there, so they are taken out again
    made_up = [w for at, text, _ in _verse(40.0) for w in _heard(at, text)]
    info: dict = {}
    out = la.fuse_with_repeats(logp, texts, DICT, SPF, sorted(heard + made_up, key=lambda w: w["t0"]), other=heard,
                               info=info)
    assert out[0] == texts and not any(out[2]) and info["repeats"] == 0
    assert starts(out[1]) == pytest.approx([2.0, 10.0, 15.0, 20.0, 60.0], abs=0.6)
    assert la.left_out_repeats(texts, out[1], heard, heard) == []  # every line covered: nothing left out


def test_a_written_in_repeat_is_marked_and_left_out_when_the_song_is_timed_again():
    from routes.karaoke import lyrics as lyr
    rows = [[{"t0": 1.0, "t1": 1.5, "score": -1}], [{"t0": 5.0, "t1": 5.5, "score": -1}], None]
    lines = lyr.careful_lines(["one", "one", "two"], rows, 30.0, [False, True, False])
    assert [(ln["text"], ln.get("repeat")) for ln in lines] == [("one", None), ("one", True)]
    assert [x["text"] for x in lyr.careful_input(lines)] == ["one"]             # the upload's own lines go in again


def test_the_worker_asks_for_repeats_and_keeps_the_lines_written_in(tmp_path, monkeypatch):
    import json
    from routes.karaoke import worker as W
    from routes.karaoke.store import Store
    st = Store(tmp_path / "state.json")
    s = st.add_song({"kind": "lrclib", "artist": "Trad", "title": "Baa Baa Black Sheep"})
    d = tmp_path / s["id"]
    d.mkdir()
    texts = ["Baa baa black sheep have you any wool", "Yes sir yes sir three bags full"]
    first = {"kind": "synced", "source": "fitted", "lrclib_id": 5,
             "lines": [{"start": 40.0, "end": 44.0, "text": texts[0]}, {"start": 44.0, "end": 48.0, "text": texts[1]}]}
    (d / "lyrics.json").write_text(json.dumps(first))
    for f in ("vocals.m4a", "instrumental.m4a"):
        (d / f).write_bytes(b"x")
    (d / "sung.json").write_text("[]")
    st.update_song(s["id"], status="ready", lyrics={"kind": "synced", "lines": first["lines"]},
                   refine={"state": "waiting", "asked_at": 1.0})
    monkeypatch.setattr(W, "song_dir", lambda sid: tmp_path / sid)
    monkeypatch.setattr(W, "info", lambda *a, **k: None)
    monkeypatch.setattr(W, "audio_seconds", lambda p: 60.0)
    monkeypatch.setattr(W.src, "lrclib_candidates", lambda *a: [])
    w = W.Worker(st)
    monkeypatch.setattr(w.duets, "want", lambda sid: None)
    row = lambda at, n: [{"t0": at + 0.4 * i, "t1": at + 0.4 * i + 0.3, "score": -1} for i in range(n)]   # noqa: E731
    asked = []

    def tool(sid, args, timeout, **kw):
        asked.append(args)
        given = json.loads(open(args[args.index("--lines") + 1]).read())
        assert [x["text"] for x in given] == texts                  # never a line an earlier pass wrote in
        return {"heard": [], "seconds": 1, "texts": [texts[0], texts[1], texts[0], texts[1]],
                "repeat": [True, True, False, False], "lines": [row(9.0, 8), row(13.0, 7), row(40.0, 8), row(44.0, 7)]}
    monkeypatch.setattr(w, "_run_yielding", tool)
    w.refine(st.next_refine())
    assert "--repeats" in asked[0]
    doc = json.loads((d / "lyrics.json").read_text())
    assert [(ln["start"], ln["text"], ln.get("repeat")) for ln in doc["lines"]] == [
        (9.0, texts[0], True), (13.0, texts[1], True), (40.0, texts[0], None), (44.0, texts[1], None)]
    assert st.s["songs"][s["id"]]["refine"]["state"] == "done"
    st.update_song(s["id"], refine={"state": "waiting", "asked_at": 2.0})      # timed again: from the upload's lines
    w.refine(st.next_refine())
    assert len(asked) == 2 and len(json.loads((d / "lyrics.json").read_text())["lines"]) == 4


def test_a_song_referred_by_itself_goes_before_the_ones_referred_in_bulk(tmp_path):
    """(3 Dec: the whole library was referred at once, 16 hours of careful passes; a song added meanwhile is next.)"""
    from routes.karaoke.store import Store
    st = Store(tmp_path / "state.json")
    ids = [st.add_song({"kind": "lrclib", "artist": "A", "title": t})["id"] for t in ("one", "two", "three")]
    for k, sid in enumerate(ids):
        st.update_song(sid, status="ready", refine={"state": "waiting", "asked_at": 10.0 + k, "bulk": k < 2})
    assert st.next_refine()["id"] == ids[2]                        # asked last, but by itself
    st.update_song(ids[2], refine={"state": "done"})
    assert st.next_refine()["id"] == ids[0]                        # then the bulk, oldest first


# ---------------------------------------------------------------- what the worker hands the careful pass
def test_a_careful_songs_lines_take_the_first_passs_times_as_the_second_opinion():
    from routes.karaoke import lyrics as lyr
    careful = lyr.careful_input([{"text": "one", "start": 9.0, "end": 9.5}, {"text": "Written by: A", "start": 0.0},
                                 {"text": "two", "start": 20.0, "end": 21.0}])
    assert careful == [{"text": "one", "start": 9.0, "end": 9.5, "by": None},
                       {"text": "two", "start": 20.0, "end": 21.0, "by": None}]
    first = lyr.careful_input([{"text": "one", "start": 1.0, "end": 2.0, "by": "heard"},
                               {"text": "two", "start": 5.0, "end": 6.0}])
    assert lyr.careful_opinion(careful, first) == first                      # the same lines: the first pass's times
    other = lyr.careful_input([{"text": "one", "start": 1.0, "end": 2.0}])
    none = [{"text": "one", "start": None, "end": None, "by": None}, {"text": "two", "start": None, "end": None, "by": None}]
    assert lyr.careful_opinion(careful, other) == none                       # other lines: no times at all
    assert lyr.careful_opinion(careful, None) == none


def test_the_first_passs_guesses_are_no_second_opinion():
    """A line nobody was heard singing, spread between its neighbours, says nothing about where it is sung (3 Dec, on
    hand-labelled songs: those guesses taken as opinions pulled lines off their place)."""
    from routes.karaoke import lyrics as lyr
    refine = _load("refine")
    texts = ["take a sad song and make it better", "la la la the choir sings alone", "remember to let her into your heart"]
    sung = [{"w": w, "t0": 10.0 + i * 0.5, "t1": 10.4 + i * 0.5} for i, w in enumerate(texts[0].split())] \
        + [{"w": w, "t0": 40.0 + i * 0.5, "t1": 40.4 + i * 0.5} for i, w in enumerate(texts[2].split())]
    lines, _ = lyr.fit_to_sung(texts, sung)
    assert [ln["by"] for ln in lines] == ["heard", "between", "heard"]
    timed, _ = lyr.fit_to_sung(texts, sung, 60.0, [5.0, 15.0, 35.0])       # a synced upload: its time, moved along
    assert [ln["by"] for ln in timed] == ["heard", "upload", "heard"] and timed[1]["start"] == pytest.approx(20.0)
    assert [refine.first_pass_span(ln) is not None for ln in lines] == [True, False, True]
    assert all(refine.first_pass_span(ln) is not None for ln in timed)
    # a song prepared before lines said how they were placed: the same upload fitted again says, or what was heard
    old = lyr.careful_input([{k: v for k, v in ln.items() if k != "by"} for ln in lines])
    assert [x["by"] for x in lyr.careful_evidence(old, timed, sung)] == ["heard", "upload", "heard"]
    assert [x["by"] for x in lyr.careful_evidence(old, None, sung)] == ["heard", "between", "heard"]
    assert [x["by"] for x in lyr.careful_evidence(old[1:], timed, sung)] == ["upload", "heard"]   # paired by text
    assert [x["by"] for x in lyr.careful_evidence(lyr.careful_input(lines), timed, sung)] == ["heard", "between", "heard"]
    assert old[1]["by"] is None                                             # the lines given are left as they were


# ---------------------------------------------------------------- the first pass: the whole lyrics at once
def test_a_line_goes_where_its_words_are_and_a_line_without_words_stays_between_its_neighbours():
    from routes.karaoke import lyrics as lyr
    lines = [{"start": 5.0, "end": 8.0, "text": "one two", "by": "heard"},
             {"start": 9.0, "end": 10.0, "text": "(x2)", "by": "between"},        # no letters: never any words
             {"start": 12.0, "end": 15.0, "text": "three four", "by": "upload"},
             {"start": 50.0, "end": 52.0, "text": "—", "by": "between"}]
    rows = [[{"t0": 30.0, "t1": 30.4}, {"t0": 30.6, "t1": 31.0}], None,           # the first line was a repeat on
            [{"t0": 33.0, "t1": 33.5}, None], None]
    assert lyr.place_at_words(lines, rows) == 2
    assert [(ln["start"], ln["end"]) for ln in lines] == [(30.0, 31.5), (30.0, 30.0), (33.0, 34.0), (50.0, 52.0)]
    assert lines[0]["words"] == rows[0] and "words" not in lines[1] and lines[0]["by"] == "heard"
    untouched = [{"start": 1.0, "end": 2.0, "text": "la"}]
    assert lyr.place_at_words(untouched, [None]) == 0 and untouched == [{"start": 1.0, "end": 2.0, "text": "la"}]


def test_the_first_pass_times_the_whole_lyrics_at_once_and_falls_back_to_line_by_line(tmp_path, monkeypatch):
    import json
    import subprocess
    from routes.karaoke import worker as W
    monkeypatch.setattr(W, "info", lambda *a, **k: None)
    texts = ["take a sad song and make it better", "remember to let her into your heart"]
    sung = [{"w": w, "t0": 10.0 + i * 0.5, "t1": 10.4 + i * 0.5} for i, w in enumerate(texts[0].split())] \
        + [{"w": w, "t0": 40.0 + i * 0.5, "t1": 40.4 + i * 0.5} for i, w in enumerate(texts[1].split())]
    (tmp_path / "sung.json").write_text(json.dumps(sung))
    monkeypatch.setattr(W, "real_heard", lambda sung, duration: sung)
    cands = [{"lrclib_id": 7, "kind": "plain", "text": "\n".join(texts)}]
    calls = []

    def tool(answer):
        def run(cmd, **kw):
            calls.append("whole" if "--heard" in cmd else "lines")
            if "--heard" in cmd:
                heard = json.loads(open(cmd[cmd.index("--heard") + 1]).read())
                assert [w["w"] for w in heard[:3]] == ["take", "a", "sad"]
                return answer
            lines = json.loads(open(cmd[cmd.index("--lines") + 1]).read())
            rows = [[{"t0": ln["start"] + 0.1 * k, "t1": ln["start"] + 0.1 * k + 0.05} for k in range(len(ln["text"].split()))]
                    for ln in lines]
            return subprocess.CompletedProcess(cmd, 0, json.dumps({"lines": rows, "seconds": 1}), "")
        return run

    # the whole lyrics at once: the second line is not where it was heard (a repeat), and goes where its words are
    rows = [[{"t0": 10.1 + 0.5 * k, "t1": 10.4 + 0.5 * k} for k in range(8)],
            [{"t0": 25.0 + 0.5 * k, "t1": 25.3 + 0.5 * k} for k in range(7)]]
    ok = subprocess.CompletedProcess([], 0, json.dumps({"lines": rows, "whole": True, "align": {}, "seconds": 2}), "")
    monkeypatch.setattr(W.pace, "run", tool(ok))
    doc = W.fit_lyrics(cands, tmp_path / "vocals.wav", 90.0, {"kind": "none", "lines": []})
    assert calls == ["whole"] and doc["source"] == "fitted"
    assert [ln["start"] for ln in doc["lines"]] == [10.1, 25.0] and doc["lines"][1]["words"] == rows[1]
    assert doc["lines"][0]["end"] == pytest.approx(10.1 + 3.5 + 0.3 + 0.5)

    # the tool fails: line by line, each line where the fit has it
    calls.clear()
    monkeypatch.setattr(W.pace, "run", tool(subprocess.CompletedProcess([], 1, "", "boom")))
    doc = W.fit_lyrics(cands, tmp_path / "vocals.wav", 90.0, {"kind": "none", "lines": []})
    assert calls == ["whole", "lines"] and [ln["start"] for ln in doc["lines"]] == [10.0, 40.0]

    # the tool is ended from outside (the song gives way): nothing is tried another way
    calls.clear()
    monkeypatch.setattr(W.pace, "run", tool(subprocess.CompletedProcess([], -15, "", "")))
    doc = W.fit_lyrics(cands, tmp_path / "vocals.wav", 90.0, {"kind": "none", "lines": []})
    assert calls == ["whole"] and all("words" not in ln for ln in doc["lines"])


# ---------------------------------------------------------------- each word's end (refine.word_ends)
def test_a_words_end_is_where_the_voice_stops_and_never_past_the_next_word():
    refine = _load("refine")
    sr = refine.SR
    t = np.arange(10 * sr) / sr
    audio = 0.001 * np.random.default_rng(1).standard_normal(len(t))
    for a, b in ((1.0, 2.5), (2.5, 3.0), (5.0, 5.2)):          # a held note, the next word straight after, a short one
        audio[int(a * sr): int(b * sr)] += 0.3 * np.sin(2 * np.pi * 220 * t[int(a * sr): int(b * sr)])
    rows = [[{"t0": 1.0, "t1": 1.04, "score": -1.0}, {"t0": 2.5, "t1": 2.54, "score": -1.0}, None],
            None, [{"t0": 5.0, "t1": 5.3, "score": -1.0}]]
    out = refine.word_ends(rows, audio.astype(np.float32))
    assert out[0][0]["t1"] == pytest.approx(2.5, abs=0.03)       # held to the next word's start, not 40 ms
    assert out[0][1]["t1"] == pytest.approx(3.0, abs=0.05)       # to where the voice stops
    assert out[0][2] is None and out[1] is None
    assert out[2][0]["t1"] == 5.3                                # an end is only ever moved later
    assert out[0][0]["t0"] == 1.0 and out[0][0]["score"] == -1.0
    assert rows[0][0]["t1"] == 1.04                              # the rows given are left as they were
