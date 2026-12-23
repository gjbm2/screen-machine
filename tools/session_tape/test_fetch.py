"""fetch.py against a folder standing in for the box, filled by the box's own recorder (show_sender.Tape)."""

from __future__ import annotations

import json
import pathlib
import sys

import numpy as np

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[1] / "tools" / "show_sender"))
sys.path.insert(0, str(HERE.parents[1]))

import fetch  # noqa: E402
import show_sender as ss  # noqa: E402


def _record(box: pathlib.Path, rid: str):
    t = ss.Tape(box, clock=lambda: 0.0)
    t.command(True, rid)
    tone = (np.sin(np.arange(4800) / 48000 * 2 * np.pi * 440) * 8000).astype("<i2").tobytes()   # 0.1 s
    t0 = t.meta["started_mono_ns"]
    for i in range(10):                                            # 1 s, then a 1 s gap: the first file finishes
        t.audio(tone, t0 + i * 100_000_000, 48000, 1)
    for i in range(5):
        t.audio(tone, t0 + 2_000_000_000 + i * 100_000_000, 48000, 1)
    t.midi([(t0 + 500_000_000, 0x90, 60, 80), (t0 + 900_000_000, 0x80, 60, 0)])
    return t


def test_the_box_is_a_buffer_finished_files_move_and_the_end_clears_it(tmp_path):
    box, out, rec = tmp_path / "box", tmp_path / "out", tmp_path / "rec"
    t = _record(box, "eve-9")
    assert fetch.main(["--id", "eve-9", "--host", str(box), "--out", str(out), "--sync"]) == 0
    raw = out / "eve-9" / "raw"
    assert (raw / "audio-0001.pcm").stat().st_size == 48000 * 2            # the finished file moved here ...
    assert not (box / "eve-9" / "audio-0001.pcm").exists()                  # ... and left the box
    assert (box / "eve-9" / "audio-0002.pcm").exists()                      # the open one stays there
    assert (raw / "midi.jsonl").exists() and (box / "eve-9" / "midi.jsonl").exists()   # MIDI copied, not moved

    t.command(True, None)                                                    # Stop
    assert fetch.main(["--id", "eve-9", "--host", str(box), "--out", str(out), "--recordings", str(rec)]) == 0
    assert not (box / "eve-9").exists()                                      # the box is left empty
    d = out / "eve-9"
    made = json.loads((d / "session.json").read_text())["made"]
    assert made["audio_s"] == 2.5 and made["silence_s"] == 1.0 and made["notes"] == 1
    assert made["raw_deleted"] and not list(raw.glob("*.pcm"))              # folded into the FLAC
    assert abs(fetch._duration(d / "eve-9.flac") - 2.5) < 0.01
    assert (d / "eve-9.m4a").stat().st_size > 0 and (d / "eve-9.mid").exists()
    # run again: nothing to pull, the audio made before stands
    assert fetch.main(["--id", "eve-9", "--host", str(box), "--out", str(out), "--recordings", str(rec),
                       "--no-pull"]) == 0
    assert json.loads((d / "session.json").read_text())["made"]["flac"] == "eve-9.flac"
