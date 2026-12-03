"""The careful pass over a song's lyrics (docs/KARAOKE.md "Lyrics off? The careful pass"). Run by Flask's karaoke
worker in the karaoke venv (deployment host.karaoke_python), never inside Flask, when someone refers a song whose
lyrics were badly timed.

    python tools/karaoke/refine.py --dir <song dir> --lines lines.json [--model turbo] [--hear fast|whisper]
                                   [--voices voices.wav] [--overlap 1] > refine.json

The worker may pin it to a GPU of its own (CUDA_VISIBLE_DEVICES: the careful-pass lane, docs/KARAOKE.md); SIGTERM
ends it cleanly (its separator stopped, its work folder gone), so a screen going live on that GPU can stop it.

The first pass hears only the separated LEAD vocal and times each line on its own, in a window round where it was
thought to be. That fails where the lead isn't what is sung: 27 Nov, Hey Jude's four-minute "na na na" coda is the
backing choir (in the backing track), so Whisper heard nothing there, and each coda line was timed in the wrong place.
This pass:

1. Rebuilds the song (backing + lead stems summed) and takes EVERY voice out of it (BS-Roformer, the all-voices
   model the worker already uses for duets): the choir, the backing vocals and the lead together. Overlap 1 by
   default (2 Dec, on the P4000: 100-130 s a song instead of 194-233 s at overlap 2; on three songs every line
   within 0.14 s of overlap 2's but one "Mmm", and the same decisions).
2. Whisper hears that voices stem as well (word timestamps): faster-whisper, as transcribe.py hears the lead (6-15 s
   instead of openai-whisper's 24-70 s); openai-whisper with --hear whisper or SM_KARAOKE_REFINE_HEAR=whisper, and by
   itself when the fast engine can't load or fails. The worker replaces the lyrics only when enough lines start
   where they were heard (lyrics.agreement), so this hearing is the judge, not the timing.
3. Places the WHOLE lyrics on the whole voices stem at once (tools/karaoke/lyric_align.py: MMS_FA's reading of
   every frame, one path over the song). Every line is placed in order against the others. Until 3 Dec this was
   torchaudio's forced_align with a free "*" before every line, and wherever the model heard the words poorly (a
   choir, rap, "whoa oh oh") lines were squeezed into a few frames or a whole chorus repeat was left to the star:
   on hand-labelled songs 10% of lines landed 5-48 s out, nearly all in repeated sections (owner, 2 Dec: "pretty
   erratic ... esp. in more repetitive segments"). Now singing left out of the lyrics is paid for; the lines that
   start where Whisper heard them, or where the first pass had them, are held there, so nothing between two such
   lines can drift past them; between them, where a line or a word was heard counts as evidence beside the model's
   own; and each word's end is found in the audio (word_ends). Measured by tools/karaoke/evals/align_eval.py.
4. With --repeats, singing the lyrics leave out although they have its words (an upload that writes a chorus once
   where the record sings it three times: 3 Dec, Baa Baa Black Sheep's one verse, sung twice) gets those lines
   written in again where they are sung (lyric_align.fuse_with_repeats), when the model makes them out there.

``lines.json`` is [{text, start, end, by}] in order (start, end: where the first pass had the line, or null: a
second opinion beside Whisper's; by "between": the first pass only guessed, no opinion). Prints (last line) {"heard": [{w, t0, t1}], "lines": [[{t0, t1, score} | null per
space-separated token] | null per line], "seconds", "stages": {mix, separate, hear, align: seconds}, "engine",
"align": {lines, anchors, disputed, moved}}; with --repeats also "texts" (the lines' texts, the written-in
repeats among them: "lines" goes with these) and "repeat" (true for a written-in line), and align has "repeats":
score is the mean log-probability of the word's characters on the
path (0 best; under about -3 the model didn't really hear it); anchors are the lines two hearings agreed on, moved
the lines the second alignment placed over 1 s from the first.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
SR = 16000
ALL_VOICES_MODEL = "model_bs_roformer_ep_317_sdr_12.9755.ckpt"
CHUNK_S = 20.0
CONTEXT_S = 2.0


def word_of(token: str) -> str:
    return re.sub(r"[^a-z']", "", token.lower()).strip("'")


def load_mono_16k(path: Path) -> np.ndarray:
    p = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"],
                       capture_output=True, check=True, timeout=300)
    return np.frombuffer(p.stdout, dtype=np.float32)


def voices_stem(d: Path, work: Path, stages: dict | None = None, overlap: int = 1) -> Path:
    """Every voice of the song, as a WAV in ``work`` (made once per careful pass). ``stages``: mix and separate's
    seconds."""
    stages = {} if stages is None else stages
    t = time.perf_counter()
    mix = work / "mix.wav"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(d / "instrumental.m4a"), "-i", str(d / "vocals.m4a"),
                    "-filter_complex", "amix=inputs=2:normalize=0", "-ac", "2", "-ar", "44100", str(mix)],
                   check=True, capture_output=True, timeout=300)
    stages["mix"] = round(time.perf_counter() - t, 1)
    t = time.perf_counter()
    out = work / "sep"
    out.mkdir()
    p = subprocess.run([sys.executable, str(HERE / "separate.py"), "--in", str(mix), "--out-dir", str(out),
                        "--model", ALL_VOICES_MODEL, "--overlap", str(overlap)], capture_output=True, text=True, timeout=1800)
    last = (p.stdout or "").strip().splitlines()[-1:] or [""]
    if p.returncode != 0 or not last[0].startswith("{") or not json.loads(last[0]).get("ok"):
        raise RuntimeError("separating every voice failed: " + (((p.stderr or "").strip().splitlines() or [last[0]])[-1])[:300])
    mix.unlink(missing_ok=True)
    stages["separate"] = round(time.perf_counter() - t, 1)
    return out / "vocals.wav"


def hear_whisper(wav: Path, model_name: str) -> list[dict]:
    """openai-whisper on torch: the careful pass's hearing until 2 Dec, unchanged (no language given)."""
    import torch
    import gpu_pace  # the worker slows it while something plays live (routes/karaoke/pace.py)
    gpu_pace.install()
    import whisper
    dev = "cuda" if torch.cuda.is_available() else "cpu"
    model = whisper.load_model(model_name, device=dev,
                               download_root=os.path.expanduser("~/.cache/screen-machine/karaoke-models/whisper"))
    res = model.transcribe(str(wav), word_timestamps=True, condition_on_previous_text=False, fp16=dev == "cuda",
                           no_speech_threshold=0.5, verbose=None)
    del model
    torch.cuda.empty_cache()
    return [{"w": w["word"].strip(), "t0": round(float(w["start"]), 3), "t1": round(float(w["end"]), 3)}
            for seg in res.get("segments", []) for w in seg.get("words", []) if w.get("word", "").strip()]


def hear(wav: Path, model_name: str, engine: str | None = None) -> tuple[list[dict], str]:
    """Every word heard on the voices stem, [{w, t0, t1}], and the engine that heard it: transcribe.py's engines
    (faster-whisper first, its measured settings), openai-whisper as this tool always ran it when asked for or when
    the fast one fails."""
    import transcribe
    order = transcribe.engine_order(engine, os.environ.get("SM_KARAOKE_REFINE_HEAR") or os.environ.get("SM_KARAOKE_HEAR"))
    engines = {"fast": lambda v, m, lang: transcribe.hear_fast(v, m, lang),
               "whisper": lambda v, m, lang: (hear_whisper(Path(v), m), None)}
    words, _lang, name = transcribe.hear(str(wav), model_name, None, order, engines)
    return words, name


def emissions(audio: np.ndarray, with_star: bool = False):
    """MMS_FA's log-probability of every letter at every frame of the song: (a torch tensor [frames, letters], the
    seconds a frame lasts, the letters' dictionary). ``with_star``: torchaudio's free star as a last column (the
    careful pass until 3 Dec; kept for tools/karaoke/evals/align_eval.py's comparison)."""
    import torch
    import gpu_pace  # the worker slows it while something plays live (routes/karaoke/pace.py)
    gpu_pace.install()
    import torchaudio

    dev = "cuda" if torch.cuda.is_available() else "cpu"
    bundle = torchaudio.pipelines.MMS_FA
    model = bundle.get_model(with_star=with_star).to(dev).eval()
    dictionary = bundle.get_dict(star="*" if with_star else None)
    # Emissions chunk by chunk (the whole song at once won't fit: attention over every frame), each with context
    # either side that is then cut away.
    n, step, ctx = len(audio), int(CHUNK_S * SR), int(CONTEXT_S * SR)
    parts = []
    with torch.inference_mode():
        for a in range(0, n, step):
            lo, hi = max(0, a - ctx), min(n, a + step + ctx)
            em, _ = model(torch.from_numpy(audio[lo:hi].copy()).unsqueeze(0).to(dev))
            fps = em.shape[1] / ((hi - lo) / SR)
            c0 = int(round((a - lo) / SR * fps))
            c1 = c0 + int(round((min(n, a + step) - a) / SR * fps))
            parts.append(em[0, c0:c1].float().cpu())
    emission = torch.cat(parts).log_softmax(-1) if parts else None
    del model
    if dev == "cuda":
        torch.cuda.empty_cache()
    return emission, (n / SR / emission.shape[0] if emission is not None and emission.shape[0] else 0.02), dictionary


def align_lyrics(audio: np.ndarray, texts: list[str], heard: list[dict] | None = None, also: list | None = None,
                 info: dict | None = None) -> list:
    """The careful pass's alignment (tools/karaoke/lyric_align.py): the whole lyrics over the whole song, singing
    left out of the lyrics paid for, the lines that start where they were ``heard`` (Whisper's words) or where
    ``also`` has them (per line: the first pass's start) held in place, and the rest placed between them. Each
    word's end is then found in the audio (word_ends)."""
    import lyric_align
    emission, spf, dictionary = emissions(audio)
    if emission is None:
        return [None] * len(texts)
    rows = lyric_align.fuse(emission.numpy(), texts, dictionary, spf, heard, also=also, info=info)
    return word_ends(rows, audio)


def align_lyrics_and_repeats(audio: np.ndarray, texts: list[str], heard: list[dict] | None = None,
                             also: list | None = None, other: list[dict] | None = None,
                             info: dict | None = None) -> tuple[list[str], list, list[bool]]:
    """align_lyrics, and singing the lyrics leave out although they have its words (a chorus written once, sung
    three times) gets those lines written in again (lyric_align.fuse_with_repeats; ``other``: the lead vocal's
    hearing, which makes a repeat surer). Returns (the lines' texts, their rows, which of them were written in)."""
    import lyric_align
    emission, spf, dictionary = emissions(audio)
    if emission is None:
        return list(texts), [None] * len(texts), [False] * len(texts)
    texts2, rows, repeat = lyric_align.fuse_with_repeats(emission.numpy(), texts, dictionary, spf, heard, also, other,
                                                         info)
    return texts2, word_ends(rows, audio), repeat


def first_pass_span(line: dict) -> tuple[float, float] | None:
    """Where the first pass had a line, (from, to), or None when it gave no start or only guessed one (``by``
    "between": spread between its neighbours, lyrics.fit_to_sung); without a usable end, long enough for its
    words."""
    start, end = line.get("start"), line.get("end")
    if not isinstance(start, (int, float)) or line.get("by") == "between":
        return None
    if not isinstance(end, (int, float)) or end <= start:
        end = start + max(3.0, 0.8 * len(str(line.get("text") or "").split()))
    return float(start), float(end)


def align_song(audio: np.ndarray, texts: list[str]) -> list:
    """One CTC path for the whole lyrics over the whole song with torchaudio's free star: the careful pass until 3
    Dec (align_lyrics now), kept so the benchmark can still measure it."""
    import torch
    import torchaudio.functional as F

    emission, sec_per_frame, dictionary = emissions(audio, with_star=True)

    # The token sequence: per line, a star (anything not in the lyrics before it), then each word's characters.
    star = dictionary["*"]
    seq: list[int] = []
    owners: list[tuple[int, int] | None] = []      # per token: (line, token index in the line) or None (a star)
    for li, text in enumerate(texts):
        seq.append(star)
        owners.append(None)
        for ti, tok in enumerate(text.split()):
            w = "".join(ch for ch in word_of(tok) if ch in dictionary)
            for ch in w:
                seq.append(dictionary[ch])
                owners.append((li, ti))
    seq.append(star)
    owners.append(None)
    blank = 0
    targets = torch.tensor([seq], dtype=torch.int32)
    # CTC needs a frame per token plus a blank between repeats: a song with more letters than frames can't align.
    if emission.shape[0] < len(seq) * 2:
        return [None] * len(texts)
    ali, scores = F.forced_align(emission.unsqueeze(0), targets, blank=blank)
    toks = F.merge_tokens(ali[0], scores[0])           # one span per target token, in order
    spans: dict[tuple[int, int], list] = {}
    for k, t in enumerate(toks):
        if k >= len(owners) or owners[k] is None:
            continue
        s = spans.setdefault(owners[k], [t.start, t.end, 0.0, 0])
        s[1], s[2], s[3] = t.end, s[2] + float(t.score), s[3] + 1
    out: list = []
    for li, text in enumerate(texts):
        row = []
        for ti, _ in enumerate(text.split()):
            s = spans.get((li, ti))
            row.append(None if s is None else {"t0": round(s[0] * sec_per_frame, 3),
                                               "t1": round(s[1] * sec_per_frame, 3),
                                               "score": round(s[2] / max(1, s[3]), 2)})
        out.append(row if any(row) else None)
    return out


END_HOP_S = 0.01         # word_ends: the voice's level every 10 ms...
END_DROP_DB = 18.0       # ...a word has ended when it falls this far below the word's own loudest...
END_FLOOR_DB = 30.0      # ...or this far below the song's singing level (its 90th percentile)
END_MAX_S = 4.0          # a word is never held longer than this
END_MIN_S = 0.08


def word_ends(rows: list, audio: np.ndarray, drop_db: float = END_DROP_DB, floor_db: float = END_FLOOR_DB) -> list:
    """``rows`` (align_song's) with each word's end where the voice really stops. A CTC aligner marks a word's
    letters at the frames where they are recognised, not for as long as they are sung: a held note ends within a
    frame or two of its start (2 Dec: 15% of the library's words were under 80 ms; 2% of hand-labelled words are),
    so the yellow filled the word long before the singer let go. The end moves later only: to where the voice
    falls ``drop_db`` below the word's loudest or ``floor_db`` below the song's singing level, never past the next
    word's start or END_MAX_S. Measured by tools/karaoke/evals/align_eval.py."""
    hop = int(END_HOP_S * SR)
    n = len(audio) // hop
    if n < 2:
        return rows
    frames = audio[: n * hop].reshape(n, hop).astype(np.float64)
    db = 10 * np.log10(np.mean(frames ** 2, axis=1) + 1e-12)
    loud = db[db > db.max() - 60]
    song_floor = (np.percentile(loud, 90) if len(loud) else db.max()) - floor_db
    words = [w for row in rows if row for w in row if w]
    words.sort(key=lambda w: w["t0"])
    out_of = {id(w): None for w in words}
    for i, w in enumerate(words):
        nxt = next((x["t0"] for x in words[i + 1:] if x["t0"] > w["t0"]), None)
        limit = min(w["t0"] + END_MAX_S, nxt if nxt is not None else n * END_HOP_S)
        a, b = int(w["t0"] / END_HOP_S), int(max(w["t1"], w["t0"] + END_MIN_S) / END_HOP_S)
        if b >= n or a >= b:
            continue
        thr = max(db[a:b + 1].max() - drop_db, song_floor)
        k, stop = b, int(limit / END_HOP_S)
        while k < min(stop, n - 1) and not (db[k] < thr and db[k + 1] < thr):
            k += 1
        out_of[id(w)] = round(max(w["t1"], min(k * END_HOP_S, limit)), 3)
    return [None if row is None else [None if w is None else {**w, "t1": out_of.get(id(w)) or w["t1"]} for w in row]
            for row in rows]


def _stop(_sig, _frame) -> None:
    """SIGTERM (the worker: a screen went live on this GPU, or the song was restarted): out through the finally
    clauses, so the separator is stopped and the work folder goes."""
    raise SystemExit(143)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", required=True)
    ap.add_argument("--lines", required=True)
    ap.add_argument("--model", default="turbo")
    ap.add_argument("--hear", default=None, help="fast (faster-whisper, the default) or whisper (openai-whisper)")
    ap.add_argument("--overlap", type=int, default=int(os.environ.get("SM_KARAOKE_REFINE_OVERLAP") or 1),
                    help="the separator's overlap (1; 2 takes twice as long and placed the lines the same)")
    ap.add_argument("--voices", help="this voices stem instead of separating one (for looking into a song)")
    ap.add_argument("--keep", help="keep the voices stem here (for looking into a song)")
    ap.add_argument("--duration", type=float, default=None, help="the song's length (not used yet)")
    ap.add_argument("--repeats", action="store_true",
                    help="write in again the lines of a repeat the lyrics leave out (the answer then has texts, repeat)")
    a = ap.parse_args()
    signal.signal(signal.SIGTERM, _stop)
    t0 = time.perf_counter()
    stages: dict[str, float] = {}
    d = Path(a.dir)
    given = json.load(open(a.lines))
    texts = [str(x.get("text") or "") for x in given]
    info: dict = {}
    work = Path(tempfile.mkdtemp(prefix="tmp-refine-", dir=d))     # tmp*: the worker clears it if cut short
    try:
        t = time.perf_counter()
        voices = Path(a.voices) if a.voices else voices_stem(d, work, stages, a.overlap)
        stages.setdefault("separate", round(time.perf_counter() - t, 1))
        print(f"refine: voices stem in {time.perf_counter() - t0:.1f} s {stages}", file=sys.stderr, flush=True)
        if a.keep:
            shutil.copy(voices, a.keep)
        t = time.perf_counter()
        heard, engine = hear(voices, a.model, a.hear)
        stages["hear"] = round(time.perf_counter() - t, 1)
        print(f"refine: heard {len(heard)} words ({engine}) in {stages['hear']} s", file=sys.stderr, flush=True)
        t = time.perf_counter()
        also = [first_pass_span(x) for x in given]
        extra: dict = {}
        if texts and a.repeats:
            try:
                lead = json.loads((d / "sung.json").read_text())
            except (OSError, ValueError):
                lead = None
            texts, lines, repeat = align_lyrics_and_repeats(load_mono_16k(voices), texts, heard, also,
                                                            lead if isinstance(lead, list) else None, info)
            extra = {"texts": texts, "repeat": repeat}
        else:
            lines = align_lyrics(load_mono_16k(voices), texts, heard, also, info) if texts else []
        stages["align"] = round(time.perf_counter() - t, 1)
    finally:
        shutil.rmtree(work, ignore_errors=True)
    print(json.dumps({"heard": heard, "lines": lines, **extra, "seconds": round(time.perf_counter() - t0, 1),
                      "stages": stages, "engine": engine, "align": info}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
