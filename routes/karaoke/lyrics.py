"""karaoke.lyrics: LRC parsing, the display's lines, and lining the lyrics up with the audio (docs/KARAOKE.md).

LRCLIB's timings fit the released recording. A YouTube copy can start a little earlier or later (a longer intro, a
cut fade), so ``estimate_offset`` slides the line starts against the separated lead vocal and keeps the shift where
singing starts at the most lines. It only moves the lyrics when the evidence is clear.
"""
from __future__ import annotations

import re
import subprocess
from pathlib import Path

import numpy as np

TAG = re.compile(r"\[(\d+):(\d+(?:[.:]\d+)?)\]")
OFFSET_TAG = re.compile(r"\[offset:\s*([+-]?\d+)\]", re.I)


def parse_lrc(lrc: str) -> list[dict]:
    """[{t, text}] sorted by time. Empty texts are kept: they mark where a line stops (an instrumental gap)."""
    out: list[dict] = []
    offset_s = 0.0
    m = OFFSET_TAG.search(lrc or "")
    if m:
        offset_s = int(m.group(1)) / 1000.0        # LRC: a positive offset shows the lyrics earlier
    for raw in (lrc or "").splitlines():
        tags = list(TAG.finditer(raw))
        if not tags:
            continue
        text = TAG.sub("", raw).strip()
        text = re.sub(r"<\d+:\d+(?:\.\d+)?>", "", text).strip()   # enhanced-LRC word stamps: not used yet
        for tg in tags:
            t = int(tg.group(1)) * 60 + float(tg.group(2).replace(":", "."))
            out.append({"t": round(max(0.0, t - offset_s), 3), "text": text})
    out.sort(key=lambda x: x["t"])
    return out


def display_lines(entries: list[dict], duration: float | None = None) -> list[dict]:
    """The lines the display shows: [{start, end, text}]. A line ends at the next stamp (sung or empty), but never
    lingers more than a sensible time for its length, so a long instrumental gap shows the count-in instead."""
    lines = []
    for i, e in enumerate(entries):
        if not e["text"]:
            continue
        nxt = entries[i + 1]["t"] if i + 1 < len(entries) else (duration or e["t"] + 6)
        words = max(1, len(e["text"].split()))
        cap = 2.0 + 0.6 * words
        lines.append({"start": e["t"], "end": round(min(nxt, e["t"] + cap), 3), "text": e["text"]})
    return lines


def plain_lines(text: str) -> list[dict]:
    return [{"start": None, "end": None, "text": ln.strip()} for ln in (text or "").splitlines() if ln.strip()]


# ---------------------------------------------------------------- lining up with the vocal
FRAME_S = 0.02


def vocal_activity(wav: Path) -> np.ndarray:
    """Per 20 ms frame, True where the separated lead vocal is singing."""
    p = subprocess.run(["ffmpeg", "-v", "error", "-i", str(wav), "-ac", "1", "-ar", "8000", "-f", "s16le", "-"],
                       capture_output=True, timeout=120, check=True)
    x = np.frombuffer(p.stdout, dtype=np.int16).astype(np.float32) / 32768.0
    n = int(8000 * FRAME_S)
    frames = x[: len(x) // n * n].reshape(-1, n)
    db = 20 * np.log10(np.sqrt((frames ** 2).mean(axis=1)) + 1e-9)
    loud = np.percentile(db, 95)
    return db > max(loud - 22.0, -50.0)


def onset_score(active: np.ndarray, starts: list[float], shift_s: float) -> float:
    """How well singing begins at the line starts moved by ``shift_s``: active just after each start, quieter just
    before it."""
    n, total = len(active), 0.0
    for s in starts:
        a = int(round((s + shift_s) / FRAME_S))
        if a < 0 or a >= n:
            continue
        after = active[a: min(n, a + 30)].mean()                      # 0.6 s after
        before = active[max(0, a - 15): a].mean() if a > 0 else 0.0   # 0.3 s before
        total += after - 0.5 * before
    return total / max(1, len(starts))


def estimate_offset(active: np.ndarray, lines: list[dict], span_s: float = 4.0, step_s: float = 0.05) -> tuple[float, float]:
    """(shift in seconds to add to every line, confidence 0..1). Returns (0, 0) unless a shift clearly beats none."""
    starts = [ln["start"] for ln in lines if ln.get("start") is not None]
    if len(starts) < 4 or not len(active):
        return 0.0, 0.0
    shifts = np.arange(-span_s, span_s + 1e-9, step_s)
    scores = np.array([onset_score(active, starts, float(s)) for s in shifts])
    best = int(scores.argmax())
    at_zero = onset_score(active, starts, 0.0)
    gain = float(scores[best] - at_zero)
    if abs(shifts[best]) < 0.1 or gain < 0.08:
        return 0.0, max(0.0, min(1.0, float(scores.max())))
    return round(float(shifts[best]), 2), max(0.0, min(1.0, gain * 2))


# ---------------------------------------------------------------- fitting the lyrics to what is actually sung
# LRCLIB is people's uploads: a song can have a dozen timed versions, for different edits, and some are wrong
# altogether (25 Nov: Happy's "Williams, Pharrell" upload put an intro and a "Bring me down" where the record has
# none, and stopped at 2:56 of a 4:00 song: the screen showed words nobody was singing). So the timings are never
# trusted: Whisper hears the separated vocal (tools/karaoke/transcribe.py), each candidate's words are matched to
# what is sung in order (the longest common subsequence of words), the candidate that matches the most sung words
# wins, and each of its lines starts when its words are really sung.
FIT_MIN_COVERAGE = 0.35      # the share of the sung words a candidate must match to be used at all
WORD_S = 0.3                 # a word's length, to place a line whose first words weren't heard
HEARD_GAP_S = 0.7            # lines from what was heard: a new line after this much quiet...
HEARD_MAX_WORDS = 9          # ...or this many words


def words_of(text: str) -> list[str]:
    """'(Clap along, if you feel)' -> ['clap', 'along', 'if', 'you', 'feel']: for matching only."""
    out = []
    for tok in (text or "").split():
        w = re.sub(r"[^a-z0-9']", "", tok.lower()).strip("'")
        if w:
            out.append(w)
    return out


def _lcs_pairs(a: list[str], b: list[str]) -> list[tuple[int, int]]:
    """The in-order matches (i in a, j in b) of the longest common subsequence: a song's repeated choruses are
    matched to the right repeat, in order, never across."""
    n, m = len(a), len(b)
    if not n or not m:
        return []
    dp = np.zeros((n + 1, m + 1), dtype=np.int32)
    bj = np.array([hash(w) for w in b])
    for i in range(1, n + 1):
        eq = bj == hash(a[i - 1])
        prev, row = dp[i - 1], dp[i]
        diag = prev[:-1] + 1
        # row[j] = max(prev[j], row[j-1], prev[j-1] + 1 if equal): the left-to-right max needs a scan
        best = np.maximum(prev[1:], np.where(eq, diag, 0))
        row[1:] = np.maximum.accumulate(best)   # row[j-1] <= row[j] always holds in an LCS table
    pairs = []
    i, j = n, m
    while i and j:
        if a[i - 1] == b[j - 1] and dp[i, j] == dp[i - 1, j - 1] + 1:
            pairs.append((i - 1, j - 1))
            i, j = i - 1, j - 1
        elif dp[i - 1, j] >= dp[i, j - 1]:
            i -= 1
        else:
            j -= 1
    return pairs[::-1]


STRAY_ANCHOR_S = 4.0        # a heard line start this far from its neighbours' shift against the upload: a stray match
STRAY_WINDOW = 5            # the neighbours: this many heard lines each side


def drop_stray_anchors(starts: list[float | None], times: list[float | None]) -> None:
    """A synced upload's lines keep their spacing in any copy of the record; only the shift between them drifts. A
    heard start whose shift (heard - upload) is far from its neighbours' is a word matched in the wrong place (27
    Nov, Hey Jude: one "Jude" pulled a coda line a minute early): it is forgotten, and placed like the unheard."""
    idx = [i for i, s in enumerate(starts) if s is not None and times[i] is not None]
    shift = {i: starts[i] - times[i] for i in idx}
    for n, i in enumerate(idx):
        near = [shift[k] for k in idx[max(0, n - STRAY_WINDOW): n + STRAY_WINDOW + 1] if k != i]
        if len(near) >= 3 and abs(shift[i] - float(np.median(near))) > STRAY_ANCHOR_S:
            starts[i] = None


def place_by_upload(starts: list[float | None], times: list[float | None], duration: float | None) -> set[int]:
    """Lines nobody was heard singing, where the upload has a time for them: the upload's time, moved by the shift
    of the heard lines either side (a straight line between the two), so a long stretch the vocal stem doesn't carry
    (a choir in the backing track) keeps the upload's own rhythm instead of an even spread."""
    known = [i for i, s in enumerate(starts) if s is not None and times[i] is not None]
    past: set[int] = set()                       # lines that would only start after the recording ends
    if not known:
        return past
    for i in range(len(starts)):
        if starts[i] is not None or times[i] is None:
            continue
        lo = max((k for k in known if k < i), default=None)
        hi = min((k for k in known if k > i), default=None)
        if lo is not None and hi is not None and times[hi] > times[lo]:
            f = (times[i] - times[lo]) / (times[hi] - times[lo])
            t = starts[lo] + f * (starts[hi] - starts[lo])
            t = min(max(t, starts[lo]), starts[hi])
        else:                                    # past the last heard line (or before the first): the shift of the
            side = [k for k in known if k < i][-STRAY_WINDOW:] if lo is not None else \
                [k for k in known if k > i][:STRAY_WINDOW]           # nearest few, not one word's
            t = times[i] + float(np.median([starts[k] - times[k] for k in side]))
        if duration and t > duration - 1.0:      # a longer edit's lines (27 Nov: I Will Survive's album
            past.add(i)                          # version, 24 lines piled at the end): this recording hasn't them
            continue
        starts[i] = max(0.0, t)
    return past


def _heard_starts(texts: list[str], sung: list[dict]) -> tuple[list[float | None], dict[int, float], dict]:
    """Where each line was heard to start (None: not heard), when its last heard word ends, and the match stats."""
    cand: list[str] = []
    owner: list[int] = []
    for li, t in enumerate(texts):
        for w in words_of(t):
            cand.append(w)
            owner.append(li)
    heard = [words_of(x["w"]) for x in sung]
    flat: list[str] = []
    at: list[int] = []
    for k, ws in enumerate(heard):
        for w in ws:
            flat.append(w)
            at.append(k)
    pairs = _lcs_pairs(cand, flat)
    stats = {"matched": len(pairs), "coverage": round(len(pairs) / max(1, len(flat)), 3),
             "precision": round(len(pairs) / max(1, len(cand)), 3)}
    first: dict[int, tuple[float, int]] = {}      # line -> (sung t0 of its first matched word, its index in the line)
    last: dict[int, float] = {}
    idx_in_line = []
    seen: dict[int, int] = {}
    for li in owner:
        idx_in_line.append(seen.get(li, 0))
        seen[li] = seen.get(li, 0) + 1
    for ci, fj in pairs:
        li, w = owner[ci], sung[at[fj]]
        if li not in first:
            first[li] = (w["t0"], idx_in_line[ci])
        last[li] = w["t1"]
    starts: list[float | None] = [None] * len(texts)
    for li, (t0, k) in first.items():
        starts[li] = max(0.0, t0 - k * WORD_S)
    return starts, last, stats


def fit_to_sung(texts: list[str], sung: list[dict], duration: float | None = None,
                times: list[float | None] | None = None) -> tuple[list[dict], dict]:
    """``texts``: a candidate's lines (in order); ``sung``: [{w, t0, t1}] heard; ``times``: the candidate's own line
    times (a synced upload's), if it has them. Returns the display lines [{start, end, text, by}] timed to the
    singing, and {matched, coverage, precision} (coverage: of the sung words). ``by`` is how the line came to its
    time: "heard" (its words were), "upload" (the upload's time, moved with the heard lines round it) or "between"
    (neither: spread evenly between its neighbours, a guess the careful pass takes no opinion from)."""
    starts, last, stats = _heard_starts(texts, sung)
    past: set[int] = set()
    if times is not None and len(times) == len(texts):
        drop_stray_anchors(starts, times)
        for li in [li for li in last if starts[li] is None]:   # a stray match's end goes with it
            del last[li]
    by = {i: "heard" for i, s in enumerate(starts) if s is not None}
    if times is not None and len(times) == len(texts):
        past = place_by_upload(starts, times, duration)
        by.update({i: "upload" for i, s in enumerate(starts) if s is not None and i not in by})
    # Lines nobody was heard singing (and no upload time to go by): between their neighbours, evenly.
    known = [i for i, s in enumerate(starts) if s is not None]
    for i in range(len(texts)):
        if starts[i] is not None or not known or i in past:
            continue
        lo = max((k for k in known if k < i), default=None)
        hi = min((k for k in known if k > i), default=None)
        if lo is not None and hi is not None:
            starts[i] = starts[lo] + (starts[hi] - starts[lo]) * (i - lo) / (hi - lo)
        elif lo is not None:
            starts[i] = starts[lo] + 3.0 * (i - lo)
        else:
            starts[i] = max(0.0, starts[hi] - 3.0 * (hi - i))
    for i in range(1, len(starts)):                 # never backwards
        if starts[i] is not None and starts[i - 1] is not None and starts[i] < starts[i - 1]:
            starts[i] = starts[i - 1]
    lines = []
    for i, text in enumerate(texts):
        if starts[i] is None:
            continue
        nxt = next((starts[k] for k in range(i + 1, len(texts)) if starts[k] is not None and starts[k] > starts[i]),
                   duration or starts[i] + 6)
        n = max(1, len(text.split()))
        end = min(nxt, last[i] + 0.5) if i in last else min(nxt, starts[i] + 2.0 + 0.6 * n)
        lines.append({"start": round(starts[i], 3), "end": round(max(end, starts[i] + 0.3), 3), "text": text,
                      "by": by.get(i, "between")})
    return lines, stats


def place_at_words(lines: list[dict], rows: list) -> int:
    """The whole lyrics timed at once (tools/karaoke/align.py --heard): ``rows`` holds, per line, each word's
    {t0, t1} or None, and a line may have MOVED from where fit_to_sung had it. In place: a line with words takes
    them, starts at its first and ends half a second after its last; a line without any (no letters in it) stays
    where it was, kept between the lines either side. Returns how many lines have words."""
    timed: list[int] = []
    for i, (ln, row) in enumerate(zip(lines, rows)):
        got = [w for w in (row or []) if w]
        if got:
            ln["words"] = row
            ln["start"], ln["end"] = round(got[0]["t0"], 3), round(got[-1]["t1"] + 0.5, 3)
            timed.append(i)
    have = set(timed)
    for i, ln in enumerate(lines):
        if i in have or not timed:
            continue
        before = max((k for k in timed if k < i), default=None)
        after = min((k for k in timed if k > i), default=None)
        lo = lines[before]["start"] if before is not None else 0.0
        hi = lines[after]["start"] if after is not None else None
        start = max(ln["start"], lo) if hi is None else min(max(ln["start"], lo), hi)
        end = max(ln.get("end") or start, start)
        ln["start"], ln["end"] = round(start, 3), round(end if hi is None else max(start, min(end, hi)), 3)
    return len(timed)


def lines_from_sung(sung: list[dict]) -> list[dict]:
    """No lyrics fit: the lines are what was heard, broken at pauses, sentence ends and every few words."""
    lines: list[dict] = []
    cur: list[dict] = []

    def flush() -> None:
        if cur:
            lines.append({"start": cur[0]["t0"], "end": round(cur[-1]["t1"] + 0.4, 3),
                          "text": " ".join(x["w"] for x in cur)})
            cur.clear()
    for x in sung:
        if cur and (x["t0"] - cur[-1]["t1"] > HEARD_GAP_S or len(cur) >= HEARD_MAX_WORDS
                    or cur[-1]["w"].endswith((".", "!", "?", ","))):
            flush()
        cur.append(x)
    flush()
    for a, b in zip(lines, lines[1:]):
        a["end"] = min(a["end"], b["start"])
    return lines


CREDIT = re.compile(r"^\s*(written|lyrics|words|music|composed|produced|arranged|composer|lyricist|songwriters?|"
                    r"producers?)(\s+by)?\s*[:：]|\b(written|composed|produced|arranged) by\b|^\s*(作词|作曲|词|曲)\s*[:：]",
                    re.I)


def credit_line(text: str, title: str = "", artist: str = "") -> bool:
    """A line nobody sings: a credit ("Written by：Brandon Flowers/Dave Keuning") or the song's own name ("Mr.
    Brightside - The Killers"), which some uploads put first (27 Nov)."""
    if CREDIT.search(text or ""):
        return True
    w = words_of(text)
    tw, aw = words_of(title), words_of(artist)
    return bool(tw and aw and w and set(w) <= set(tw) | set(aw) | {"by", "feat", "ft"} and set(aw) & set(w)
                and set(tw) <= set(w))


def candidate_lines(c: dict, title: str = "", artist: str = "") -> list[tuple[str, float | None]]:
    """A lyrics candidate's sung lines in order, each with the upload's own time (None for a plain upload); credits
    and the song's name left out."""
    if c.get("kind") == "synced":
        rows = [(e["text"], e["t"]) for e in parse_lrc(c.get("lrc") or "") if e["text"]]
    else:
        rows = [(ln.strip(), None) for ln in (c.get("text") or "").splitlines()
                if ln.strip() and not re.fullmatch(r"\[.*\]", ln.strip())]
    return [(t, at) for t, at in rows if not credit_line(t, title, artist)]


def candidate_texts(c: dict, title: str = "", artist: str = "") -> list[str]:
    """A lyrics candidate's sung lines, in order (synced or plain alike: only the words are used)."""
    return [t for t, _ in candidate_lines(c, title, artist)]


def candidate_times(c: dict, title: str = "", artist: str = "") -> list[float | None] | None:
    """A synced candidate's own time for each line candidate_texts gives (None for a plain one)."""
    if c.get("kind") != "synced":
        return None
    return [t for _, t in candidate_lines(c, title, artist)]


FIT_NEAR_BEST = 0.97         # uploads matching this share of the best match count are as good a match...


def best_fit(cands: list[dict], sung: list[dict], duration: float | None = None, title: str = "",
             artist: str = "") -> tuple[dict | None, list[dict], dict]:
    """The candidate whose words match the most of what is sung, its lines timed to the singing, and its stats;
    (None, [], best stats) when none reaches FIT_MIN_COVERAGE. ...and of those, the one with the fewest words nobody
    sings wins (27 Nov: I Will Survive's album-version upload matched 403 sung words with 232 more never sung, the
    single edit's matched 398 with 33)."""
    fits = []
    for c in cands:
        texts = candidate_texts(c, title, artist)
        if not texts:
            continue
        lines, st = fit_to_sung(texts, sung, duration, candidate_times(c, title, artist))
        fits.append((c, lines, st))
    if not fits:
        return None, [], {"matched": 0, "coverage": 0.0}
    top = max(st["matched"] for _, _, st in fits)
    near = [f for f in fits if f[2]["matched"] >= FIT_NEAR_BEST * top]
    best = max(near, key=lambda f: (f[2]["precision"], f[2]["matched"]))
    if best[2].get("coverage", 0) < FIT_MIN_COVERAGE:
        return None, [], best[2]
    return best


# ---------------------------------------------------------------- the careful pass (tools/karaoke/refine.py)
CAREFUL_AGREE_S = 2.0        # a line the careful pass places this close to where it was heard agrees
CAREFUL_MIN_AGREE = 0.6      # the share of heard lines that must agree, or the careful pass is not used
# Words any line can have: a line made of these ("Na, na, na, na-na-na-naa", "yeah, yeah") is matched to whichever
# repeat comes first, so where it was "heard" says nothing (27 Nov, Hey Jude's coda).
FILLER = {"na", "naa", "nah", "la", "da", "doo", "ba", "sha", "yeah", "yea", "oh", "ooh", "oo", "ah", "aah", "hey",
          "woah", "whoa", "wo", "mm", "mmm", "hmm", "uh", "huh", "ha", "eh", "baby", "yeh", "ay", "ayy"}


def telling(text: str) -> bool:
    """A line with at least three words that aren't FILLER: where it is heard is evidence."""
    return sum(1 for w in words_of(text.replace("-", " ")) if w not in FILLER) >= 3


def merge_heard(lead: list[dict], voices: list[dict]) -> list[dict]:
    """What was heard on the lead stem, and what was heard on the every-voice stem where the lead heard nothing."""
    taken = sorted((w["t0"], w["t1"]) for w in lead)
    out = list(lead)
    for w in voices:
        if not any(a < w["t1"] and w["t0"] < b for a, b in taken):
            out.append(w)
    return sorted(out, key=lambda w: w["t0"])


def careful_input(lines: list[dict], title: str = "", artist: str = "") -> list[dict]:
    """[{text, start, end, by}] for tools/karaoke/refine.py: careful_texts' lines with where the first pass had
    them (a second opinion on where each line is sung: tools/karaoke/lyric_align.py) and how it came to that
    (fit_to_sung's ``by``; None: not recorded, careful_evidence works it out). Lines a careful pass wrote in
    itself (``repeat``) are left out: the upload's own lines go in, each time."""
    return [{"text": str(ln["text"]), "start": ln.get("start"), "end": ln.get("end"), "by": ln.get("by")}
            for ln in lines if str(ln.get("text") or "").strip() and not credit_line(ln["text"], title, artist)
            and not ln.get("repeat")]                # a repeat an earlier careful pass wrote in: found again, or not


def careful_opinion(given: list[dict], first: list[dict] | None) -> list[dict]:
    """``given`` (careful_input of a song's lines) for a song whose lines are already a careful pass's: their times
    are that pass's own, no second opinion, so each line takes the first pass's (``first``: careful_input of
    lyrics.first.json's lines) when those are the same lines, and no time otherwise."""
    if first is not None and [x["text"] for x in first] == [x["text"] for x in given]:
        return [dict(x) for x in first]
    return [{"text": x["text"], "start": None, "end": None, "by": None} for x in given]


def careful_evidence(given: list[dict], fitted: list[dict] | None, heard: list[dict]) -> list[dict]:
    """``given`` (careful_input) with every line's ``by`` filled in, so refine.py can leave out the first pass's
    guesses: a line the first pass only spread between its neighbours ("between") says nothing about where it is
    sung, and taken as a second opinion it pulled lines off their place (3 Dec, on hand-labelled songs: mean word
    error 0.32 s with the guesses, 0.25 s without). A line's own ``by`` stands; else it is the same upload's
    line fitted again now (``fitted``: best_fit's lines); else "heard" when its words were heard on the lead
    vocal (``heard``) and "between" when not."""
    out = [dict(x) for x in given]
    again: dict[int, str] = {}
    j = 0
    for i, x in enumerate(out):
        k = next((k for k in range(j, len(fitted or [])) if fitted[k]["text"] == x["text"]), None)
        if k is not None:
            again[i], j = fitted[k].get("by"), k + 1
    starts, _, _ = _heard_starts([x["text"] for x in out], heard)
    for i, x in enumerate(out):
        if x.get("by") is None:
            x["by"] = again.get(i) or ("heard" if starts[i] is not None else "between")
    return out


def careful_texts(lines: list[dict], title: str = "", artist: str = "") -> list[str]:
    """The lines the careful pass times: a song's current lines without credits and the song's name. Lines the first
    pass squeezed into no time are kept: mostly they ARE sung, by voices the lead stem hasn't (27 Nov: Bohemian
    Rhapsody's "Bismillah" choir)."""
    return [str(ln["text"]) for ln in lines
            if str(ln.get("text") or "").strip() and not credit_line(ln["text"], title, artist)]


def careful_lines(texts: list[str], rows: list, duration: float | None = None,
                  repeat: list[bool] | None = None) -> list[dict]:
    """The display lines from the careful pass's whole-song alignment: each line starts at its first word, ends at
    its last (or the next line), with every word's {t0, t1} (None for a token without letters). ``repeat``: per
    text, the careful pass wrote the line in itself (a repeat the upload leaves out): the line says so."""
    lines: list[dict] = []
    for i, (text, row) in enumerate(zip(texts, rows)):
        got = [w for w in (row or []) if w]
        if not got:
            continue
        words = [{"t0": w["t0"], "t1": w["t1"]} if w else None for w in row]
        lines.append({"start": round(got[0]["t0"], 3), "end": round(got[-1]["t1"] + 0.5, 3), "text": text,
                      "words": words})
        if repeat is not None and i < len(repeat) and repeat[i]:
            lines[-1]["repeat"] = True
    for a, b in zip(lines, lines[1:]):
        a["end"] = round(max(a["start"] + 0.3, min(a["end"], b["start"])), 3)
    if lines and duration:
        lines[-1]["end"] = round(min(lines[-1]["end"], duration), 3)
    return lines


def agreement(lines: list[dict], texts: list[str], heard: list[dict], times: list[float | None] | None = None) -> dict:
    """How well ``lines`` (one per text, in order) start where their words were heard: {heard, agree, share,
    median_s}. Only telling lines count, and not heard starts that are stray matches (drop_stray_anchors)."""
    starts, _, _ = _heard_starts(texts, heard)
    if times is not None and len(times) == len(texts):
        drop_stray_anchors(starts, times)
    by_text: dict[int, float] = {}
    j = 0
    for i, t in enumerate(texts):                   # the careful lines skip textless ones: pair them back by text
        if j < len(lines) and lines[j]["text"] == t:
            by_text[i] = lines[j]["start"]
            j += 1
    d = [abs(by_text[i] - s) for i, s in enumerate(starts) if s is not None and i in by_text and telling(texts[i])]
    ok = sum(1 for x in d if x <= CAREFUL_AGREE_S)
    return {"heard": len(d), "agree": ok, "share": round(ok / len(d), 3) if d else None,
            "median_s": round(float(np.median(d)), 2) if d else None}
