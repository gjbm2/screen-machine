"""tools/karaoke/transcribe.py (the engines' order and fallback, its rows, where the language is judged) and
tools/karaoke/gpu_pace.py's Pacer (the pacing of a tool with no torch forward to hook). No GPU, no model."""
import importlib.util

import numpy as np
import pytest

import smconfig


def _load(name: str):
    spec = importlib.util.spec_from_file_location(f"karaoke_{name}", smconfig.REPO_ROOT / "tools" / "karaoke" / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


tr = _load("transcribe")
gpu_pace = _load("gpu_pace")


# ---------------------------------------------------------------- the tool's rows and engines
def test_rows_are_the_workers_shape_and_blanks_go():
    rows = tr.word_rows([(" Hello", 1.23456, 1.5), ("  ", 2.0, 2.1), ("world.", 2, 2.4444)])
    assert rows == [{"w": "Hello", "t0": 1.235, "t1": 1.5}, {"w": "world.", "t0": 2.0, "t1": 2.444}]


def test_fast_engine_first_and_whisper_alone_when_asked():
    assert tr.engine_order(None, None) == ["fast", "whisper"]
    assert tr.engine_order(None, "") == ["fast", "whisper"]
    assert tr.engine_order(None, "whisper") == ["whisper"]
    assert tr.engine_order(None, " Whisper ") == ["whisper"]
    assert tr.engine_order("whisper", None) == ["whisper"]
    assert tr.engine_order("fast", "whisper") == ["fast", "whisper"]      # the flag over the environment
    assert tr.engine_order(None, "anything-else") == ["fast", "whisper"]


def test_the_old_engine_hears_it_when_the_fast_one_fails(capsys):
    calls = []

    def fast(vocal, model, language):
        calls.append("fast")
        raise ImportError("no faster_whisper")

    def whisper(vocal, model, language):
        calls.append("whisper")
        return [{"w": "la", "t0": 0.0, "t1": 0.2}], "en"

    words, lang, engine = tr.hear("v.wav", "turbo", None, ["fast", "whisper"], {"fast": fast, "whisper": whisper})
    assert (calls, engine, lang, len(words)) == (["fast", "whisper"], "whisper", "en", 1)
    assert "the fast engine failed" in capsys.readouterr().err


def test_the_fast_engine_alone_when_it_works_and_the_last_error_is_raised():
    ok = lambda v, m, l: ([], "en")                                        # noqa: E731

    def never(v, m, l):
        raise AssertionError("not called")

    assert tr.hear("v.wav", "turbo", None, ["fast", "whisper"], {"fast": ok, "whisper": never})[2] == "fast"

    def broken(v, m, l):
        raise RuntimeError("cuda gone")

    with pytest.raises(RuntimeError, match="cuda gone"):
        tr.hear("v.wav", "turbo", None, ["fast", "whisper"], {"fast": broken, "whisper": broken})


def test_the_language_is_judged_where_the_singing_is_loudest():
    rate = 100
    audio = np.zeros(200 * rate, dtype=np.float32)        # 200 s: a silent intro, quiet singing, the chorus at 120 s
    audio[40 * rate:60 * rate] = 0.1
    audio[120 * rate:150 * rate] = 0.5
    at = tr.loudest_window(audio, rate=rate, window_s=30, hop_s=5)
    assert at == 120 * rate
    assert tr.loudest_window(audio[:20 * rate], rate=rate, window_s=30, hop_s=5) == 0    # shorter than a window
    assert tr.loudest_window(np.zeros(0, dtype=np.float32), rate=rate) == 0


# ---------------------------------------------------------------- pacing without torch
class Clock:
    def __init__(self):
        self.t, self.slept = 0.0, []

    def __call__(self):
        return self.t

    def sleep(self, d):
        self.slept.append(d)
        self.t += d


def _pacer(tmp_path, share):
    f = tmp_path / "share"
    if share is not None:
        f.write_text(share)
    c = Clock()
    return gpu_pace.Pacer(str(f), clock=c, sleep=c.sleep), c, f


def test_share_file_read_and_bounded(tmp_path):
    f = tmp_path / "s"
    assert gpu_pace.read_share(None) == 1.0
    assert gpu_pace.read_share(str(f)) == 1.0             # no file: flat out
    for text, want in (("0.40", 0.4), ("0.001", 0.05), ("7", 1.0), ("", 1.0), ("soon", 1.0)):
        f.write_text(text)
        assert gpu_pace.read_share(str(f)) == want


def test_pacer_sleeps_to_the_share(tmp_path):
    p, c, f = _pacer(tmp_path, "0.40")
    c.t += 0.05
    assert p() == 0.0                                     # under RUN_S of work: not yet
    c.t += 0.35
    assert p() == pytest.approx(0.4 * (1 / 0.4 - 1))      # 0.4 s of work at a 0.4 share: 0.6 s of rest
    c.t += 0.2
    assert p() == pytest.approx(0.3)                      # counted from the end of the last rest
    f.write_text("1.00")                                  # flat out again (re-read after 0.5 s)
    c.t += 1.0
    assert p() == 0.0
    assert p.slept == pytest.approx(0.9) and sum(c.slept) == pytest.approx(0.9)


def test_pacer_rest_is_capped_and_no_file_never_sleeps(tmp_path):
    p, c, _ = _pacer(tmp_path, "0.05")
    c.t += 3.0
    assert p() == gpu_pace.MAX_SLEEP_S
    p, c, _ = _pacer(tmp_path / "none", None)
    c.t += 5.0
    assert p() == 0.0 and c.slept == []
    assert gpu_pace.Pacer("")() == 0.0                    # no SM_PACE_FILE at all


def test_wrap_paces_the_named_calls_only(tmp_path):
    p, c, _ = _pacer(tmp_path, "0.50")

    class Model:
        is_multilingual = True

        def encode(self, x):
            c.t += 1.0
            return x * 2

        def generate(self):
            c.t += 0.5
            raise RuntimeError("out of memory")

        def other(self):
            c.t += 1.0
            return "other"

    m = p.wrap(Model(), ("encode", "generate"))
    assert m.is_multilingual is True
    assert m.encode(21) == 42 and c.slept == [pytest.approx(1.0)]
    with pytest.raises(RuntimeError):
        m.generate()
    assert c.slept[-1] == pytest.approx(0.5) and len(c.slept) == 2     # paced though it failed
    assert m.other() == "other" and len(c.slept) == 2
