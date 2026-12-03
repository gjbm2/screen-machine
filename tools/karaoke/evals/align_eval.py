"""How accurately karaoke times each word, measured against hand-labelled word onsets (docs/KARAOKE.md "Measuring the
word timing"). Run in the careful pass's venv, on its GPU:

    CUDA_VISIBLE_DEVICES=1 ~/.venvs/sm-karaoke-cu126/bin/python tools/karaoke/evals/align_eval.py [--variants a,b]
        [--songs N] [--data DIR]

The benchmark is JamendoLyrics (github.com/f90/jamendolyrics: 20 English CC songs, every word's onset labelled by
hand; the field's standard test, Stoller et al. 2019, Durand et al. 2023). Clone it once into
~/.cache/screen-machine/karaoke-eval/jamendolyrics (783 MB, not in git). Each song's stems are made once with the
tools the worker uses (separate.py: the all-voices model the careful pass aligns to, and the lead model the first pass
hears) and kept beside it.

Each variant aligns the song's real lyrics (its lines, as the careful pass would be given them) and is scored by the
field's measures over every word: AAE (mean absolute onset error, s), the median, the share within 0.1 / 0.3 / 0.5 s,
and the bias (mean signed error: + is late); word ends the same way, and "short": the share of words whose end comes
before half the word is sung (the yellow fills ahead of the singer). A song's alignment is kept beside its stem
(careful_rows.json), so variants that only change what is done with it cost nothing. Published systems reach AAE ~0.2 s on this set (Durand et al. 2023).
Prints a table and writes results.json beside the data.
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import subprocess
import sys
import time
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
KARAOKE = HERE.parent
sys.path.insert(0, str(KARAOKE))

import lyric_align  # noqa: E402
import refine  # noqa: E402  (the careful pass's own alignment)

DATA = Path(os.path.expanduser("~/.cache/screen-machine/karaoke-eval"))
SR = refine.SR


def songs(data: Path) -> list[str]:
    with open(data / "jamendolyrics" / "JamendoLyrics.csv") as f:
        return [r["Filepath"][:-4] for r in csv.DictReader(f) if r["Language"] == "English"]


def stem(data: Path, name: str, kind: str) -> Path:
    """``kind`` voices (every voice: the careful pass's input) or lead (the lead vocal: the first pass's), made once."""
    out = data / "stems" / name / kind
    wav = out / "vocals.wav"
    if wav.is_file():
        return wav
    out.mkdir(parents=True, exist_ok=True)
    model = refine.ALL_VOICES_MODEL if kind == "voices" else None
    cmd = [sys.executable, str(KARAOKE / "separate.py"), "--in", str(data / "jamendolyrics" / "mp3" / f"{name}.mp3"),
           "--out-dir", str(out), "--overlap", "1"] + (["--model", model] if model else [])
    t = time.perf_counter()
    p = subprocess.run(cmd, capture_output=True, text=True, timeout=1800)
    if p.returncode != 0 or not wav.is_file():
        raise RuntimeError(f"{name} {kind}: " + ((p.stderr or p.stdout).strip().splitlines() or ["?"])[-1][:300])
    (out / "instrumental.wav").unlink(missing_ok=True)
    print(f"  {name}: {kind} stem in {time.perf_counter() - t:.0f} s", file=sys.stderr, flush=True)
    return wav


class Stems(dict):
    """A song's stems, each made the first time a variant asks for it."""
    def __init__(self, data: Path, name: str):
        super().__init__()
        self.data, self.name = data, name

    def __missing__(self, kind: str) -> Path:
        self[kind] = stem(self.data, self.name, kind)
        return self[kind]


def truth(data: Path, name: str) -> tuple[list[str], list[tuple[float, float]]]:
    """The song's lines and every word's labelled (onset, end), in order (a line's words are its space-separated
    tokens)."""
    root = data / "jamendolyrics"
    texts = [ln.strip() for ln in (root / "lyrics" / f"{name}.txt").read_text().splitlines() if ln.strip()]
    with open(root / "annotations" / "words" / f"{name}.csv") as f:
        gold = [(float(r["word_start"]), float(r["word_end"])) for r in csv.DictReader(f)]
    n = sum(len(t.split()) for t in texts)
    if n != len(gold):
        raise ValueError(f"{name}: {n} words in the lyrics, {len(gold)} labelled")
    return texts, gold


def flat_rows(rows: list, texts: list[str]) -> list[dict | None]:
    out: list[dict | None] = []
    for text, row in zip(texts, rows):
        out += list(row) if row else [None] * len(text.split())
    return out


def aligned(st: Stems, texts: list[str], kind: str) -> list:
    """refine.align_song's rows for this song over its ``kind`` stem, kept beside the stem (aligning is the GPU part:
    variants that only change what is done with the rows then cost nothing)."""
    f = st[kind].parent / "careful_rows.json"
    if f.is_file():
        return json.loads(f.read_text())
    rows = refine.align_song(refine.load_mono_16k(st[kind]), texts)
    f.write_text(json.dumps(rows))
    return rows


def emis(st: Stems, kind: str):
    """(log-probabilities [frames, letters], seconds per frame, dictionary) for the song's ``kind`` stem, kept beside
    it: the GPU part of the new alignment, so its variants are then numpy only."""
    d = st[kind].parent
    f, meta = d / "emission.npy", d / "emission.json"
    if f.is_file() and meta.is_file():
        m = json.loads(meta.read_text())
        return np.load(f), m["spf"], m["dictionary"]
    em, spf, dictionary = refine.emissions(refine.load_mono_16k(st[kind]))
    np.save(f, em.numpy().astype(np.float32))
    meta.write_text(json.dumps({"spf": spf, "dictionary": dictionary}))
    return np.load(f), spf, dictionary


def heard_words(st: Stems, kind: str = "lead") -> list[dict]:
    """Whisper's words on the stem (transcribe.py, as the worker hears a song), kept beside it."""
    kept = st[kind].parent / "sung.json"
    if kept.is_file():
        return json.loads(kept.read_text())
    sung = _tool_json([str(KARAOKE / "transcribe.py"), "--vocal", str(st[kind])])["words"]
    kept.write_text(json.dumps(sung))
    return sung


def _gap(price, kind="voices", **kw):
    def run(texts: list[str], st: Stems) -> list:
        logp, spf, dictionary = emis(st, kind)
        rows, _ = lyric_align.align(logp, texts, dictionary, spf, price, **kw)
        return flat_rows(rows or [None] * len(texts), texts)
    run.__doc__ = f"One path over the {kind} stem with the gap priced at {price} (lyric_align.align)."
    return run


def _fuse(kind="voices", hear="lead", also=None, ends=False, **kw):
    def run(texts: list[str], st: Stems) -> list:
        logp, spf, dictionary = emis(st, kind)
        al = lyric_align.heard_spans(texts, heard_words(st, also)) if also else None
        info: dict = {}
        rows = lyric_align.fuse(logp, texts, dictionary, spf, heard_words(st, hear), also=al, info=info, **kw)
        run.info = info
        if ends:
            rows = refine.word_ends(rows, refine.load_mono_16k(st[kind]))
        return flat_rows(rows, texts)
    run.__doc__ = (f"lyric_align.fuse over the {kind} stem, heard on the {hear} stem"
                   + (f", with the {also} stem's heard starts as the first pass's" if also else "") + f" ({kw or 'defaults'}).")
    return run


# ------------------------------------------------------------------ variants: (texts, stems) -> [{t0, t1} | None]
def v_careful(texts: list[str], st: Stems) -> list:
    """The careful pass today: one CTC path over the all-voices stem."""
    return flat_rows(aligned(st, texts, "voices"), texts)


def v_careful_lead(texts: list[str], st: Stems) -> list:
    """The same alignment over the lead stem instead."""
    return flat_rows(aligned(st, texts, "lead"), texts)


def v_ends(texts: list[str], st: Stems) -> list:
    """The careful pass, each word's end then found in the voices stem (refine.word_ends)."""
    rows = aligned(st, texts, "voices")
    return flat_rows(refine.word_ends(rows, refine.load_mono_16k(st["voices"])), texts)


def _lyrics_module():
    """routes/karaoke/lyrics.py (plain Python and numpy), loaded by path: this venv has no Flask."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("karaoke_lyrics", KARAOKE.parent.parent / "routes" / "karaoke" / "lyrics.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _tool_json(args: list[str]) -> dict:
    p = subprocess.run([sys.executable, *args], capture_output=True, text=True, timeout=1800)
    last = (p.stdout or "").strip().splitlines()[-1:] or [""]
    if p.returncode != 0 or not last[0].startswith("{"):
        raise RuntimeError(((p.stderr or "").strip().splitlines() or ["no output"])[-1][:300])
    return json.loads(last[0])


def v_first(texts: list[str], st: Stems) -> list:
    """The first pass (worker.fit_lyrics): Whisper hears the lead stem, the lines are placed where their words were
    heard (lyrics.fit_to_sung; no upload times here), then each line's words are aligned in a window round it
    (align.py), and the line starts at its first word."""
    lead = st["lead"]
    sung = heard_words(st, "lead")
    lines, _ = _lyrics_module().fit_to_sung(texts, sung)
    by_text = iter(lines)
    placed = []
    for t in texts:                                  # fit_to_sung drops lines it can't place: keep the order
        placed.append(next((ln for ln in by_text if ln["text"] == t), None))
    f = lead.parent / "first_lines.json"
    f.write_text(json.dumps([ln for ln in placed if ln]))
    rows = iter(_tool_json([str(KARAOKE / "align.py"), "--vocal", str(lead), "--lines", str(f)])["lines"])
    out: list = []
    for t, ln in zip(texts, placed):
        row = next(rows) if ln else None
        if not row and ln:                           # no word timing: the display sweeps the line evenly
            n = len(t.split())
            step = (ln["end"] - ln["start"]) / max(1, n)
            row = [{"t0": ln["start"] + k * step, "t1": ln["start"] + (k + 1) * step} for k in range(n)]
        out += list(row) if row else [None] * len(t.split())
    return out


def first_pass(texts: list[str], st: Stems) -> list:
    """The first pass's lines as the worker leaves them (fit_lyrics), one per text or None, each with "heard": the
    line was heard on the lead stem (else it was placed between its neighbours). Kept beside the lead stem."""
    lead = st["lead"]
    keep = lead.parent / "first_pass.json"
    if keep.is_file():
        got = json.loads(keep.read_text())
        if got.get("texts") == texts:
            return got["lines"]
    lyr = _lyrics_module()
    sung = heard_words(st, "lead")
    lines, _ = lyr.fit_to_sung(texts, sung)
    starts, _, _ = lyr._heard_starts(texts, sung)
    by_text = iter(lines)
    placed = [next((ln for ln in by_text if ln["text"] == t), None) for t in texts]
    f = lead.parent / "first_lines.json"
    f.write_text(json.dumps([ln for ln in placed if ln]))
    rows = iter(_tool_json([str(KARAOKE / "align.py"), "--vocal", str(lead), "--lines", str(f)])["lines"])
    got = [ln for ln in placed if ln]
    for ln in got:                                   # as worker.add_word_times and fit_lyrics
        words = next(rows)
        if words:
            ln["words"] = words
            ends = [w["t1"] for w in words if w]
            if ends:
                ln["end"] = round(max(ln["end"], ends[-1] + 0.2), 3)
        w = next((x for x in ln.get("words") or [] if x), None)
        if w and w["t0"] < ln["end"]:
            ln["start"] = round(w["t0"], 3)
    for x, y in zip(got, got[1:]):
        y["start"] = max(y["start"], x["start"])
        x["end"] = min(x["end"], y["start"]) if y["start"] > x["start"] else x["end"]
    for i, ln in enumerate(placed):
        if ln:
            ln["heard"] = starts[i] is not None
    keep.write_text(json.dumps({"texts": texts, "lines": placed}))
    return placed


def _prod(heard_only: bool = False, ends: bool = False):
    def run(texts: list[str], st: Stems) -> list:
        logp, spf, dictionary = emis(st, "voices")
        al = [None if ln is None or (heard_only and not ln["heard"]) else refine.first_pass_span(ln)
              for ln in first_pass(texts, st)]
        rows = lyric_align.fuse(logp, texts, dictionary, spf, heard_words(st, "voices"), also=al)
        if ends:
            rows = refine.word_ends(rows, refine.load_mono_16k(st["voices"]))
        return flat_rows(rows, texts)
    run.__doc__ = ("The careful pass as the worker runs it: the every-voice stem, heard there, and the first pass's "
                   "lines as the second opinion" + (" (only those heard on the lead stem)." if heard_only else "."))
    return run


def _first_whole(opinion: str = "all", ends: bool = False):
    def run(texts: list[str], st: Stems) -> list:
        sung = heard_words(st, "lead")
        lyr = _lyrics_module()
        lines, _ = lyr.fit_to_sung(texts, sung)
        starts, _, _ = lyr._heard_starts(texts, sung)
        by_text = iter(lines)
        placed = [next((ln for ln in by_text if ln["text"] == t), None) for t in texts]
        al = None if opinion == "none" else [
            None if ln is None or (opinion == "heard" and starts[i] is None) else (ln["start"], ln["end"])
            for i, ln in enumerate(placed)]
        logp, spf, dictionary = emis(st, "lead")
        rows = lyric_align.fuse(logp, texts, dictionary, spf, sung, also=al)
        if ends:
            rows = refine.word_ends(rows, refine.load_mono_16k(st["lead"]))
        return flat_rows(rows, texts)
    run.__doc__ = (f"The first pass with the whole lyrics over the lead stem at once (align.py --heard): heard on the "
                   f"lead stem, the fitted lines as the second opinion ({opinion}).")
    return run


def v_first_new(texts: list[str], st: Stems) -> list:
    """The first pass as align.py now runs it: the lines placed where their words were heard (lyrics.fit_to_sung, as
    v_first), then the whole lyrics over the LEAD stem by lyric_align.fuse, those lines as the second opinion."""
    sung = heard_words(st, "lead")
    lines, _ = _lyrics_module().fit_to_sung(texts, sung)
    by_text = iter(lines)
    placed = [next((ln for ln in by_text if ln["text"] == t), None) for t in texts]
    logp, spf, dictionary = emis(st, "lead")
    rows = lyric_align.fuse(logp, texts, dictionary, spf, sung,
                            also=[None if ln is None else (ln["start"], ln["end"]) for ln in placed])
    return flat_rows(rows, texts)


VARIANTS = {"careful": v_careful, "first_new": v_first_new, "prod": _prod(), "prod_h": _prod(True),
            "prod_ends": _prod(ends=True), "prod_h_ends": _prod(True, ends=True),
            "fw_all": _first_whole("all"), "fw_heard": _first_whole("heard"), "fw_none": _first_whole("none"),
            "fw_all_ends": _first_whole("all", True), "fw_none_ends": _first_whole("none", True), "careful_lead": v_careful_lead, "ends": v_ends, "first": v_first,
            "star": _gap(None, line_frame=0.0), "gap3": _gap(3.0, line_frame=0.0),
            "gap3_lead": _gap(3.0, "lead", line_frame=0.0),
            "lf02": _gap(3.0, line_frame=0.02), "lf05": _gap(3.0, line_frame=0.05), "lf10": _gap(3.0, line_frame=0.1),
            "lf20": _gap(3.0, line_frame=0.2),
            "f2_lf0": _fuse(hear="voices", also="lead", line_frame=0.0),
            "f2_lf02": _fuse(hear="voices", also="lead", line_frame=0.02),
            "f2_lf10": _fuse(hear="voices", also="lead", line_frame=0.1),
            "f2_lf20": _fuse(hear="voices", also="lead", line_frame=0.2),
            "f2_cap1": _fuse(hear="voices", also="lead", near_cost=(1.0, 4.0, 1.0)),
            "f2_cap15": _fuse(hear="voices", also="lead", near_cost=(1.0, 4.0, 1.5)),
            "f2_cap25": _fuse(hear="voices", also="lead", near_cost=(1.0, 4.0, 2.5)),
            "f2_cap3": _fuse(hear="voices", also="lead", near_cost=(1.0, 4.0, 3.0)),
            "f2_tol05": _fuse(hear="voices", also="lead", near_cost=(0.5, 4.0, 2.0)),
            "f2_tol15": _fuse(hear="voices", also="lead", near_cost=(1.5, 4.0, 2.0)),
            "f2_noalso": _fuse(hear="voices"),
            "g_w1": _fuse(hear="voices", also="lead", word_cost=(0.1, 4.0, 2.0)),
            "g_w2": _fuse(hear="voices", also="lead", word_cost=(0.2, 4.0, 2.0)),
            "g_w3": _fuse(hear="voices", also="lead", word_cost=(0.3, 4.0, 2.0)),
            "g_w2_t05": _fuse(hear="voices", also="lead", word_cost=(0.2, 4.0, 2.0), near_cost=(0.5, 4.0, 2.0)),
            "g_w2_r8": _fuse(hear="voices", also="lead", word_cost=(0.2, 8.0, 2.0)),
            "g_w2_c3": _fuse(hear="voices", also="lead", word_cost=(0.2, 4.0, 3.0)),
            "f2_noword": _fuse(hear="voices", also="lead", word_cost=None),
            "f2_w1": _fuse(hear="voices", also="lead", word_cost=(0.4, 4.0, 1.0)),
            "f2_w3": _fuse(hear="voices", also="lead", word_cost=(0.4, 4.0, 3.0)),
            "f2_wt2": _fuse(hear="voices", also="lead", word_cost=(0.2, 4.0, 2.0)),
            "f2_wt6": _fuse(hear="voices", also="lead", word_cost=(0.6, 4.0, 2.0)),
            # the lead stem aligned (what a song keeps on disk), heard on both
            "retime": _fuse("lead", hear="voices", also="lead"),
            "retime_ends": _fuse("lead", hear="voices", also="lead", ends=True),
            "fuse": _fuse(), "fuse_lead": _fuse("lead"), "fuse_v": _fuse(hear="voices"),
            # as the careful pass runs it: the voices stem aligned and heard, the first pass's starts (the lead heard)
            "fuse2": _fuse(hear="voices", also="lead"), "new": _fuse(hear="voices", also="lead", ends=True)}


def _stats(err: np.ndarray, pre: str = "") -> dict:
    a = np.abs(err)
    return {pre + "aae": round(float(a.mean()), 3), pre + "median": round(float(np.median(a)), 3),
            pre + "in_0.1": round(float((a <= 0.1).mean()), 3), pre + "in_0.3": round(float((a <= 0.3).mean()), 3),
            pre + "in_0.5": round(float((a <= 0.5).mean()), 3), pre + "bias": round(float(err.mean()), 3)}


def score(pred: list, gold: list[tuple[float, float]]) -> dict:
    """Onsets by the field's measures; ends the same way (end_*), and the share of words that end before half their
    labelled length is sung (short: the yellow fills ahead of the singer)."""
    pairs = [(p, g) for p, g in zip(pred, gold) if p]
    miss = len(pred) - len(pairs)
    if not pairs:
        return {"n": 0, "missing": miss}
    on = np.array([p["t0"] - g[0] for p, g in pairs])
    end = np.array([p["t1"] - g[1] for p, g in pairs])
    short = np.mean([p["t1"] - g[0] < 0.5 * (g[1] - g[0]) for p, g in pairs])
    return {"n": len(pairs), "missing": miss, **_stats(on), **_stats(end, "end_"), "short": round(float(short), 3)}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default=str(DATA))
    ap.add_argument("--variants", default="careful")
    ap.add_argument("--songs", type=int, default=0, help="only the first N songs")
    ap.add_argument("--out", default=None, help="results file (default <data>/results.json)")
    a = ap.parse_args()
    data = Path(a.data)
    names = songs(data)[: a.songs or None]
    want = [v.strip() for v in a.variants.split(",") if v.strip()]
    per: dict[str, dict[str, dict]] = {v: {} for v in want}
    allerr: dict[str, tuple[list, list]] = {v: ([], []) for v in want}
    for name in names:
        texts, gold = truth(data, name)
        st = Stems(data, name)
        for v in want:
            t = time.perf_counter()
            pred = VARIANTS[v](texts, st)
            per[v][name] = {**score(pred, gold), "seconds": round(time.perf_counter() - t, 1),
                            **(getattr(VARIANTS[v], "info", None) or {})}
            allerr[v][0].extend(pred)
            allerr[v][1].extend(gold)
            print(f"  {name[:40]:40s} {v:16s} {per[v][name]}", file=sys.stderr, flush=True)
    total = {v: score(*allerr[v]) for v in want}
    print(f"\n{'variant':14s} {'words':>6s} {'miss':>5s} | onset: {'AAE':>6s} {'median':>7s} {'<0.1':>6s} {'<0.3':>6s} "
          f"{'bias':>6s} | end: {'AAE':>6s} {'<0.3':>6s} {'bias':>6s} {'short':>6s}")
    for v, s in total.items():
        g = lambda k: s.get(k, 0)  # noqa: E731
        print(f"{v:14s} {s['n']:6d} {s['missing']:5d} |        {g('aae'):6.3f} {g('median'):7.3f} {g('in_0.1'):6.1%} "
              f"{g('in_0.3'):6.1%} {g('bias'):+6.3f} |      {g('end_aae'):6.3f} {g('end_in_0.3'):6.1%} "
              f"{g('end_bias'):+6.3f} {g('short'):6.1%}")
    out = Path(a.out) if a.out else data / "results.json"
    out.write_text(json.dumps({"at": time.strftime("%Y-%m-%d %H:%M"), "total": total, "songs": per}, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
