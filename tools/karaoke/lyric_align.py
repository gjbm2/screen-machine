"""Placing a song's lyrics on its singing: the alignment the careful pass runs (tools/karaoke/refine.py; docs/KARAOKE.md
"Lyrics off? The careful pass"). Plain numpy: no torch here, so it is tested without a GPU
(tests/unit/test_karaoke_lyric_align.py) and measured on hand-labelled songs (tools/karaoke/evals/align_eval.py).

What it is given: the acoustic model's log-probability of every letter at every frame of the song (MMS_FA: ~50 frames
a second, 28 letters and a blank), the lyrics' lines, and optionally where each line was heard to start by something
else (Whisper's words matched to the lyrics, an upload's line times).

Why it is not torchaudio's forced_align with a star (the careful pass until 3 Dec): the star was free. A frame given
to the star cost nothing, whatever was sung in it, so wherever the model heard the words poorly (a choir, rap, "whoa
oh oh") it was cheaper to squeeze a line into a few frames, or to leave a whole chorus repeat to the star, than to lay
the line over its singing: 10% of the benchmark's lines landed 5-48 s out, nearly all in repeated sections, and 16% of
words were given under half their length. Here:

1. **The gap between lines is priced like any other explanation of the audio** (``gap_emission``). A gap frame costs
   what the model's best guess for that frame costs (silence: the blank, as inside a line), and a frame where the
   model hears a letter costs ``lam`` more. So singing left unexplained is paid for, a letter laid where it is sung
   earns ``lam`` over leaving it to the gap, and nothing is gained by squeezing a line.
2. **Lines that two independent hearings agree on are locked** (``fuse``). The aligner is precise but can take the
   wrong repeat; Whisper is coarse but hears words, and takes the wrong repeat in other places (it matches a line to
   another chorus when it missed one). Where the first alignment and the heard start agree (within AGREE_S), the line
   is an anchor (on the benchmark: 667 of 868 lines, not one over 2 s out). The second alignment keeps each anchor
   within ANCHOR_S of its place, so the lines between two anchors can only move between them.
3. **Between anchors the heard words are matched again, and count as evidence, not as a rule** (``fuse``). Only what
   was heard between the two anchors is matched to the lines between them (a match can no longer reach another
   repeat), and each letter of a line laid away from where the line was then heard pays for it: nothing within
   HEARD_TOL_S of the heard span, HEARD_RATE a second beyond, HEARD_CAP at most. So where the model can't make the
   words out, the line goes where it was heard; where the model hears the line clearly somewhere else, the model
   wins.
   The same for single words (``fuse``, WORD_*): a word of a line both hearings agree on, heard by Whisper at a
   time, pays for being laid away from it, so the words the model can't make out go where they were heard, not
   squeezed against the next word it could.
4. **A line holds together** (LINE_FRAME): a frame inside a line costs a little, so a word the model can't make out
   stays by the rest of its line, not wherever in the gap before the line its letters cost least.
"""
from __future__ import annotations

import re

import numpy as np

BLANK = 0
NEG = -1e30
#: The price of a gap frame where the model hears a letter, over that letter's own log-probability (nats).
GAP_PRICE = 3.0
AGREE_S = 1.5            # the first alignment and the heard start this close: the line is an anchor
ANCHOR_S = 1.0           # an anchor's line starts within this of where the first alignment had it
HEARD_TOL_S = 1.0        # a letter this close to where its line was heard pays nothing (Whisper's times are this loose)
HEARD_RATE = 4.0         # ...beyond that, this many nats a second...
HEARD_CAP = 2.0          # ...and never more than this: what a clearly made-out line outweighs, letter for letter
WORD_TOL_S = 0.2         # the same for a word heard at a time: its letters this close to the heard word pay nothing,
WORD_RATE = 4.0          # ...beyond that this many nats a second,
WORD_CAP = 2.0           # ...and never more than this
#: What a frame inside a line costs (nats; 50 frames a second), so a line holds together: a word the model can't
#: make out stays by the rest of its line, not wherever in the gap before it its letters cost least (3 Dec: the
#: commonest error left, a line's first word 1-3 s early).
LINE_FRAME = 0.05
WORD_S = 0.3             # a word's length, to place a line whose first words weren't heard
MAX_LINE_S = 20.0        # a line's letters all fall within this of its latest allowed start


def word_of(token: str) -> str:
    """'(Ooh,' -> 'ooh'; "don't" -> "don't"; '—' -> ''."""
    return re.sub(r"[^a-z']", "", token.lower()).strip("'")


def gap_emission(logp: np.ndarray, price: float = GAP_PRICE) -> np.ndarray:
    """Per frame, what it costs to call the frame "not in the lyrics": the blank's log-probability, or the likeliest
    letter's less ``price``, whichever is better. ``price`` None: free (0 everywhere), torchaudio's star."""
    if price is None:
        return np.zeros(logp.shape[0], dtype=np.float32)
    return np.maximum(logp[:, BLANK], logp[:, 1:].max(axis=1) - price).astype(np.float32)


def sequence(texts: list[str], dictionary: dict[str, int], gap: int) -> tuple[list[int], list[tuple[int, int] | None]]:
    """The token sequence of the lyrics: before every line and after the last, a gap; then each word's letters.
    Returns it with, per token, (line, word index in the line) or None for a gap."""
    seq: list[int] = []
    owners: list[tuple[int, int] | None] = []
    for li, text in enumerate(texts):
        seq.append(gap)
        owners.append(None)
        for ti, tok in enumerate(text.split()):
            for ch in word_of(tok):
                if ch in dictionary:
                    seq.append(dictionary[ch])
                    owners.append((li, ti))
    seq.append(gap)
    owners.append(None)
    return seq, owners


def viterbi(em: np.ndarray, seq: list[int], lo: np.ndarray | None = None, hi: np.ndarray | None = None,
            prior: tuple | None = None, stay: np.ndarray | None = None):
    """The best CTC path of ``seq`` over ``em`` [frames, tokens] (log-probabilities; column BLANK the blank).
    ``lo``/``hi``: per token of ``seq``, the first and last frame it may occupy (None: anywhere). ``prior``:
    (token indices, first free frames, last free frames, the same for a second free span (first > last: none), costs per
    frame, caps): entering one of those tokens at a frame outside its free spans costs its ``per frame`` for each
    frame from the nearer one, its cap at most. ``stay``: per CTC
    state (blank, token, blank, ...), what a frame spent there costs. Returns (first frame,
    last frame, mean log-probability) per token and the path's total, or None when no path fits."""
    T, L = em.shape[0], len(seq)
    S = 2 * L + 1
    if T < L:
        return None
    tok = np.full(S, BLANK, dtype=np.int64)
    tok[1::2] = seq
    skip = np.zeros(S, dtype=bool)                  # s-2 -> s: over the blank between two different tokens
    skip[3::2] = tok[3::2] != tok[1:-2:2]
    s_lo = np.zeros(S, dtype=np.int64)
    s_hi = np.full(S, T - 1, dtype=np.int64)
    if lo is not None:
        s_lo[1::2] = lo
        s_lo[2::2] = lo                             # the blank after a token: no earlier than the token
    if hi is not None:
        s_hi[1::2] = hi
        s_hi[0:-1:2] = hi                           # the blank before a token: no later than the token
    score = np.full(S, NEG, dtype=np.float64)
    score[0], score[1] = em[0, BLANK], em[0, tok[1]]
    score[(s_lo > 0)] = NEG
    back = np.zeros((T, S), dtype=np.uint8)
    cand = np.full((3, S), NEG, dtype=np.float64)
    ar = np.arange(S)
    if prior is not None:
        p_state = 2 * np.asarray(prior[0], dtype=np.int64) + 1
        p_lo, p_hi = np.asarray(prior[1], dtype=np.float64), np.asarray(prior[2], dtype=np.float64)
        p_lo2, p_hi2 = np.asarray(prior[3], dtype=np.float64), np.asarray(prior[4], dtype=np.float64)
        p_rate, p_cap = np.asarray(prior[5], dtype=np.float64), np.asarray(prior[6], dtype=np.float64)

        def away(t):
            d = np.maximum(0.0, np.maximum(p_lo - t, t - p_hi))
            return np.minimum(d, np.maximum(0.0, np.maximum(p_lo2 - t, t - p_hi2)))
        score[p_state] -= np.minimum(p_cap, p_rate * away(0))
    for t in range(1, T):
        cand[0] = score
        cand[1, 1:] = score[:-1]
        cand[2, 2:] = np.where(skip[2:], score[:-2], NEG)
        if prior is not None:
            pen = np.minimum(p_cap, p_rate * away(t))
            cand[1, p_state] -= pen
            cand[2, p_state] -= pen
        b = cand.argmax(axis=0)
        back[t] = b
        score = cand[b, ar] + em[t, tok]
        if stay is not None:
            score -= stay
        score[(s_lo > t) | (s_hi < t)] = NEG
    s = S - 1 if score[S - 1] >= score[S - 2] else S - 2
    total = float(score[s])
    if total <= NEG / 2:
        return None
    first = np.full(L, -1, dtype=np.int64)
    last = np.full(L, -1, dtype=np.int64)
    summed = np.zeros(L, dtype=np.float64)
    for t in range(T - 1, -1, -1):
        if s % 2:
            k = s // 2
            if last[k] < 0:
                last[k] = t
            first[k] = t
            summed[k] += em[t, tok[s]]
        s -= int(back[t, s])
    mean = summed / np.maximum(1, last - first + 1)
    return first, last, mean, total


def windows(owners: list, n_lines: int, frames: int, fps: float, start_lo: list, start_hi: list,
            end_hi: list | None = None):
    """Per token, the frames it may occupy, from each line's allowed start [start_lo, start_hi] in seconds (None: no
    limit on that side). A line's first letter starts inside its line's window; its other letters fall from the
    window's start to MAX_LINE_S after its end, and never after the next limited line's latest start (lines keep their
    order); the gap before a line, from the previous line's earliest start to this line's latest."""
    big = frames - 1
    a = [0 if v is None else int(max(0, v) * fps) for v in start_lo]
    b = [big if v is None else int(min(frames / fps, v) * fps) for v in start_hi]
    for i in range(1, n_lines):                     # a line can't start before the one before it may
        a[i] = max(a[i], a[i - 1])
    for i in range(n_lines - 2, -1, -1):            # ...or after the one after it must have
        b[i] = min(b[i], b[i + 1])
    lo = np.zeros(len(owners), dtype=np.int64)
    hi = np.full(len(owners), big, dtype=np.int64)
    line, seen = -1, set()
    for k, o in enumerate(owners):
        if o is None:                               # the gap before line `line + 1`
            nxt = line + 1
            lo[k] = a[line] if line >= 0 else 0
            hi[k] = b[nxt] if nxt < n_lines else big
            line = nxt
            continue
        li = o[0]
        lo[k] = a[li]
        tail = b[li + 1] if li + 1 < n_lines else big
        if end_hi is not None and end_hi[li] is not None:
            tail = min(tail, int(end_hi[li] * fps))
        hi[k] = b[li] if li not in seen else min(big, tail, b[li] + int(MAX_LINE_S * fps))
        seen.add(li)
    return lo, hi


def rows_of(texts: list[str], owners: list, res, sec_per_frame: float) -> list:
    """viterbi's result as the careful pass's rows: per line, per space-separated token, {t0, t1, score} or None."""
    first, last, mean, _ = res
    spans: dict[tuple[int, int], list] = {}
    for k, o in enumerate(owners):
        if o is None:
            continue
        s = spans.setdefault(o, [first[k], last[k], 0.0, 0])
        s[1], s[2], s[3] = last[k], s[2] + float(mean[k]), s[3] + 1
    out: list = []
    for li, text in enumerate(texts):
        row = []
        for ti, _ in enumerate(text.split()):
            s = spans.get((li, ti))
            row.append(None if s is None else {"t0": round(float(s[0]) * sec_per_frame, 3),
                                               "t1": round(float(s[1] + 1) * sec_per_frame, 3),
                                               "score": round(s[2] / max(1, s[3]), 2)})
        out.append(row if any(row) else None)
    return out


def line_start(row) -> float | None:
    return next((w["t0"] for w in row or [] if w), None)


def line_end(row) -> float | None:
    return next((w["t1"] for w in reversed(row or []) if w), None)


def align(logp: np.ndarray, texts: list[str], dictionary: dict[str, int], sec_per_frame: float,
          price: float | None = GAP_PRICE, start_lo: list | None = None, start_hi: list | None = None,
          end_hi: list | None = None, near: list | None = None, near_cost: tuple = (HEARD_TOL_S, HEARD_RATE, HEARD_CAP),
          line_frame: float = LINE_FRAME, near_words: list | None = None,
          word_cost: tuple = (WORD_TOL_S, WORD_RATE, WORD_CAP)):
    """The lyrics over the whole song in one path. ``start_lo``/``start_hi``: per line, limits on its start (s, or
    None). ``near``: per line, the span it is thought to be sung in ((from, to) in seconds, a list of one or two such
    spans, or None): each of its letters laid further than near_cost[0] outside the nearer one costs near_cost[1] a
    second, near_cost[2] at most.
    ``near_words``: per line, None or per space-separated token the span that word was heard in (or None), costed
    by ``word_cost`` the same way and instead of the line's span. ``line_frame``: what a frame
    inside a line costs (LINE_FRAME). Returns (rows, total) or (None, None) when it can't fit (more
    letters than frames, or the limits leave no path)."""
    gap = logp.shape[1]
    seq, owners = sequence(texts, dictionary, gap)
    em = np.concatenate([logp, gap_emission(logp, price)[:, None]], axis=1)
    lo = hi = None
    if start_lo is not None or start_hi is not None:
        n = len(texts)
        lo, hi = windows(owners, n, logp.shape[0], 1.0 / sec_per_frame, start_lo or [None] * n,
                         start_hi or [None] * n, end_hi)
    prior = None
    if near is not None or near_words is not None:
        fps = 1.0 / sec_per_frame
        idx, p_lo, p_hi, p_lo2, p_hi2, p_rate, p_cap = [], [], [], [], [], [], []
        far = 1e18                                              # a second span that is never the nearer one
        for k, o in enumerate(owners):
            if o is None:
                continue
            li, ti = o
            wspan = near_words[li][ti] if near_words is not None and near_words[li] is not None else None
            if wspan is not None:
                got, cost = [wspan], word_cost
            else:
                got, cost = (near[li] if near is not None else None), near_cost
                if got is None:
                    continue
                got = [got] if isinstance(got[0], (int, float)) else list(got)[:2]
            idx.append(k)
            p_lo.append((got[0][0] - cost[0]) * fps)
            p_hi.append((got[0][1] + cost[0]) * fps)
            p_lo2.append((got[1][0] - cost[0]) * fps if len(got) > 1 else far)
            p_hi2.append((got[1][1] + cost[0]) * fps if len(got) > 1 else -far)
            p_rate.append(cost[1] / fps)
            p_cap.append(cost[2])
        if idx:
            prior = (idx, p_lo, p_hi, p_lo2, p_hi2, p_rate, p_cap)
    stay = None
    if line_frame:
        letter = np.array([o is not None for o in owners])
        stay = np.zeros(2 * len(seq) + 1)
        stay[1::2] = np.where(letter, line_frame, 0.0)
        stay[2:-1:2] = np.where(letter[:-1] & letter[1:], line_frame, 0.0)     # the blank between two letters
    res = viterbi(em, seq, lo, hi, prior, stay)
    if res is None:
        return None, None
    return rows_of(texts, owners, res, sec_per_frame), res[3]


def match_words(text: str) -> list[str]:
    """'(Clap along, if you feel)' -> ['clap', 'along', 'if', 'you', 'feel']: for matching to what was heard."""
    out = []
    for tok in (text or "").replace("-", " ").split():
        w = re.sub(r"[^a-z0-9']", "", tok.lower()).strip("'")
        if w:
            out.append(w)
    return out


def lcs_pairs(a: list[str], b: list[str]) -> list[tuple[int, int]]:
    """The in-order matches (i in a, j in b) of the longest common subsequence."""
    n, m = len(a), len(b)
    if not n or not m:
        return []
    dp = np.zeros((n + 1, m + 1), dtype=np.int32)
    ids: dict[str, int] = {}
    ai = np.array([ids.setdefault(w, len(ids)) for w in a])
    bi = np.array([ids.setdefault(w, len(ids)) for w in b])
    for i in range(1, n + 1):
        prev = dp[i - 1]
        best = np.maximum(prev[1:], np.where(bi == ai[i - 1], prev[:-1] + 1, 0))
        dp[i, 1:] = np.maximum.accumulate(best)
    pairs = []
    i, j = n, m
    while i and j:
        if ai[i - 1] == bi[j - 1] and dp[i, j] == dp[i - 1, j - 1] + 1:
            pairs.append((i - 1, j - 1))
            i, j = i - 1, j - 1
        elif dp[i - 1, j] >= dp[i, j - 1]:
            i -= 1
        else:
            j -= 1
    return pairs[::-1]


def heard_match(texts: list[str], heard: list[dict]) -> tuple[list, list]:
    """Where each line and each of its words was heard: ``heard`` is [{w, t0, t1}] in order (Whisper's words); the
    lines' words are matched to them in order. Returns (per line (from, to) or None, per line a list with (t0, t1)
    or None per space-separated token). A line starts at its first matched word, less WORD_S for each of its words
    before that one, and ends where its last matched word does, plus WORD_S for each of its words after."""
    cand: list[str] = []
    owner: list[tuple[int, int, int]] = []          # (line, index among the line's matching words, token index)
    count: dict[int, int] = {}
    for li, t in enumerate(texts):
        k = 0
        for ti, tok in enumerate(t.split()):
            for w in match_words(tok):
                cand.append(w)
                owner.append((li, k, ti))
                k += 1
        count[li] = k
    flat: list[str] = []
    at: list[int] = []
    for k, x in enumerate(heard):
        for w in match_words(str(x.get("w") or "")):
            flat.append(w)
            at.append(k)
    spans: list = [None] * len(texts)
    words: list = [[None] * len(t.split()) for t in texts]
    for ci, fj in lcs_pairs(cand, flat):
        li, k, ti = owner[ci]
        w = heard[at[fj]]
        t0, t1 = float(w["t0"]), float(w["t1"])
        if words[li][ti] is None:
            words[li][ti] = (t0, max(t0, t1))
        end = t1 + (count[li] - 1 - k) * WORD_S
        if spans[li] is None:
            spans[li] = (max(0.0, t0 - k * WORD_S), end)
        else:
            spans[li] = (spans[li][0], max(spans[li][0], end))
    return spans, words


def heard_spans(texts: list[str], heard: list[dict]) -> list[tuple[float, float] | None]:
    """heard_match's lines."""
    return heard_match(texts, heard)[0]


def heard_starts(texts: list[str], heard: list[dict]) -> list[float | None]:
    """heard_spans' starts."""
    return [None if v is None else v[0] for v in heard_spans(texts, heard)]


def fuse(logp: np.ndarray, texts: list[str], dictionary: dict[str, int], sec_per_frame: float,
         heard: list[dict] | None = None, price: float = GAP_PRICE, info: dict | None = None,
         near_cost: tuple = (HEARD_TOL_S, HEARD_RATE, HEARD_CAP), also: list | None = None,
         line_frame: float = LINE_FRAME, word_cost: tuple | None = (WORD_TOL_S, WORD_RATE, WORD_CAP)) -> list:
    """The careful pass's alignment (the module's 1-4). ``heard``: Whisper's words [{w, t0, t1}] in song order;
    ``also``: per line, where something else has it ((from, to) in seconds or None: the first pass's line), which
    makes an anchor as a heard start does. ``info`` (optional) is filled with {lines, anchors, disputed, moved}. Returns rows as
    ``rows_of``; all None when the lyrics can't fit."""
    n = len(texts)
    info = {} if info is None else info
    info.update(lines=n, anchors=0, disputed=0, moved=0)
    rows, _ = align(logp, texts, dictionary, sec_per_frame, price, line_frame=line_frame)
    if rows is None:
        return [None] * n
    spans, heard_w = heard_match(texts, heard) if heard else ([None] * n, [None] * n)
    hs = [None if v is None else v[0] for v in spans]
    al_span = list(also) if also is not None and len(also) == n else [None] * n
    al = [None if v is None else v[0] for v in al_span]
    if not any(h is not None for h in hs) and not any(v is not None for v in al):
        return rows
    starts = [line_start(r) for r in rows]
    anchor = [s is not None and any(v is not None and abs(s - v) <= AGREE_S for v in (h, a))
              for s, h, a in zip(starts, hs, al)]
    info["anchors"] = sum(anchor)
    info["disputed"] = sum(1 for s, a in zip(starts, anchor) if s is not None and not a)
    if not any(anchor):
        return rows
    # An anchor that agrees with where it was heard: its words go by where each was heard too.
    near_w: list = [None] * n
    if word_cost is not None:
        for k in range(n):
            if anchor[k] and hs[k] is not None and abs(starts[k] - hs[k]) <= AGREE_S:
                near_w[k] = heard_w[k]
    # Between anchors: what was heard there, matched to the lines there (never to another repeat's words).
    near: list = [None] * n
    end_s = logp.shape[0] * sec_per_frame
    i = 0
    while i < n:
        if anchor[i] or starts[i] is None:
            i += 1
            continue
        j = i
        while j < n and not anchor[j]:
            j += 1
        t_a = (line_start(rows[i - 1]) or 0.0) if i > 0 else 0.0     # the anchor's start is what was agreed, not its end
        t_b = (line_start(rows[j]) or end_s) if j < n else end_s
        # Where each of these lines may be: where the whole song's matching heard it, and where ``also`` has it,
        # when those are between the two anchors (two places when they differ: the alignment then takes the one
        # the audio and the lines round it bear out). A line heard outside the anchors was matched to another
        # repeat's words: it is matched again, to what was heard between the anchors only.
        inside = lambda v: v is not None and t_a - 0.3 <= v <= t_b + 0.3            # noqa: E731
        local = None
        for k in range(i, j):
            cands, words = [], None
            if inside(hs[k]):
                cands.append(spans[k])
                words = heard_w[k]
            elif hs[k] is not None:
                if local is None:
                    between = [w for w in (heard or []) if t_a - 0.3 <= float(w["t0"]) <= t_b + 0.3]
                    local = heard_match(texts[i:j], between) if between else ([None] * (j - i), [None] * (j - i))
                if local[0][k - i] is not None:
                    cands.append(local[0][k - i])
                    words = local[1][k - i]
            if inside(al[k]) and not (cands and abs(al[k] - cands[0][0]) <= AGREE_S):
                cands.append(al_span[k])
                words = None                            # two places, or the first pass's alone: no word is pinned
            if cands:
                near[k] = cands
                near_w[k] = words if word_cost is not None else None
        i = j
    lo = [s - ANCHOR_S if a else None for s, a in zip(starts, anchor)]
    hi = [s + ANCHOR_S if a else None for s, a in zip(starts, anchor)]
    again, _ = align(logp, texts, dictionary, sec_per_frame, price, lo, hi, near=near, near_cost=near_cost,
                     line_frame=line_frame, near_words=near_w if any(v is not None for v in near_w) else None,
                     word_cost=word_cost or (WORD_TOL_S, WORD_RATE, WORD_CAP))
    if again is None:
        return rows
    info["moved"] = sum(1 for r0, r1 in zip(rows, again)
                        if line_start(r0) is not None and line_start(r1) is not None
                        and abs(line_start(r0) - line_start(r1)) > 1.0)
    return again


# ---------------------------------------------------------------- singing the lyrics leave out: a repeat written once
REPEAT_MIN_WORDS = 8     # this many heard words in a row outside every line...
REPEAT_MIN_S = 5.0       # ...over at least this long...
REPEAT_GAP_S = 4.0       # ...(nothing heard for this long ends the stretch)...
REPEAT_PAD_S = 1.5       # ...(a word this close to a line belongs to it)...
REPEAT_SHARE = 0.75      # ...are a repeat when this share of them are the words of a run of the lyrics' lines,
REPEAT_LINE_SHARE = 0.6  # each of those lines with this share of its words among them,
REPEAT_CONFIRM = 0.5     # (confirmed: this share of them heard at the same time by the other hearing too)
REPEAT_MIN_SCORE = -4.0  # the copied lines are kept when the model then makes them out this well in that stretch,
REPEAT_SURE_SCORE = -3.0 # or this well when the other hearing has no such stretch (Whisper can make a repeat up)


def line_span(row) -> tuple[float, float] | None:
    got = [w for w in row or [] if w]
    return (got[0]["t0"], got[-1]["t1"]) if got else None


def left_out_stretches(rows: list, heard: list[dict]) -> list[list[dict]]:
    """The stretches of ``heard`` words ([{w, t0, t1}]) that no line of ``rows`` (the lyrics as aligned) covers."""
    spans = [v for v in (line_span(r) for r in rows) if v is not None]
    runs: list[list[dict]] = []
    cur: list[dict] = []
    for w in heard or []:
        m = (float(w["t0"]) + float(w["t1"])) / 2
        if any(a - REPEAT_PAD_S <= m <= b + REPEAT_PAD_S for a, b in spans):
            if cur:
                runs.append(cur)
            cur = []
        elif cur and float(w["t0"]) - float(cur[-1]["t1"]) > REPEAT_GAP_S:
            runs.append(cur)
            cur = [w]
        else:
            cur.append(w)
    if cur:
        runs.append(cur)
    return [r for r in runs if sum(len(match_words(str(w.get("w") or ""))) for w in r) >= REPEAT_MIN_WORDS
            and float(r[-1]["t1"]) - float(r[0]["t0"]) >= REPEAT_MIN_S]


def confirmed(run: list[dict], other: list[dict]) -> float:
    """The share of a stretch's words that ``other`` (another hearing of the song) has too, within a second."""
    by_word: dict[str, list[float]] = {}
    for w in other or []:
        for x in match_words(str(w.get("w") or "")):
            by_word.setdefault(x, []).append((float(w["t0"]) + float(w["t1"])) / 2)
    n = ok = 0
    for w in run:
        m = (float(w["t0"]) + float(w["t1"])) / 2
        for x in match_words(str(w.get("w") or "")):
            n += 1
            ok += any(abs(t - m) <= 1.0 for t in by_word.get(x, ()))
    return ok / n if n else 0.0


def repeated_lines(texts: list[str], run: list[dict]) -> list[int]:
    """The run of lines (indices, consecutive) whose words a stretch of heard words is, in order; [] when it is not a
    repeat of anything the lyrics have (an ad-lib, talk, sounds)."""
    hw = [x for w in run for x in match_words(str(w.get("w") or ""))]
    lw = [match_words(t) for t in texts]
    if not hw:
        return []
    known = set(hw)
    best: tuple = (0, 0, [])                             # (matched, -block words, lines)
    for i in range(len(texts)):
        if not lw[i] or not known & set(lw[i]):
            continue
        block: list[str] = []
        owner: list[int] = []
        for j in range(i, len(texts)):
            block += lw[j]
            owner += [j] * len(lw[j])
            if len(block) > 1.5 * len(hw) + 4:
                break
            pairs = lcs_pairs(block, hw)
            if len(pairs) < REPEAT_SHARE * len(hw):
                continue
            got: dict[int, int] = {}
            for bi, _ in pairs:
                got[owner[bi]] = got.get(owner[bi], 0) + 1
            if all(not lw[k] or got.get(k, 0) >= REPEAT_LINE_SHARE * len(lw[k]) for k in range(i, j + 1)):
                cand = (len(pairs), -len(block), list(range(i, j + 1)))
                if cand[:2] > best[:2]:
                    best = cand
    return best[2]


def left_out_repeats(texts: list[str], rows: list, heard: list[dict], other: list[dict] | None = None) -> list[dict]:
    """Singing the lyrics leave out although they have its words: an upload that writes a chorus once and the record
    sings it three times (3 Dec: Baa Baa Black Sheep's one verse, sung twice; 12 of 336 library songs). ``rows``: the
    lyrics as aligned; ``heard``: Whisper's words on the stem aligned to; ``other``: another hearing (the lead
    vocal's). Returns, in song order, [{before, lines, from, to, confirmed}]: copies of ``lines`` (indices into
    texts) belong before line ``before`` (len(texts): at the end), sung between ``from`` and ``to``; confirmed:
    the other hearing has the stretch too."""
    out: list[dict] = []
    starts = [None if v is None else v[0] for v in (line_span(r) for r in rows)]
    for run in left_out_stretches(rows, heard):
        t0, t1 = float(run[0]["t0"]), float(run[-1]["t1"])
        lines = repeated_lines(texts, run)
        if not lines:
            continue
        before = next((i for i, s in enumerate(starts) if s is not None and s > t0), len(texts))
        out.append({"before": before, "lines": lines, "from": round(t0, 3), "to": round(t1, 3),
                    "confirmed": other is not None and confirmed(run, other) >= REPEAT_CONFIRM})
    return out


def with_repeats(texts: list[str], also: list | None, repeats: list[dict]) -> tuple[list[str], list, list]:
    """The lyrics with the left-out repeats written in: (texts, also, origin). ``also`` gets None for a copied line
    (nothing else has an opinion on it); origin is None for a line of the lyrics, and the repeat (left_out_repeats'
    entry) for a copy."""
    at: dict[int, list[dict]] = {}
    for r in repeats:
        at.setdefault(r["before"], []).append(r)
    al = list(also) if also is not None and len(also) == len(texts) else [None] * len(texts)
    t2: list[str] = []
    a2: list = []
    origin: list = []
    for i in range(len(texts) + 1):
        for r in at.get(i, ()):
            for k in r["lines"]:
                t2.append(texts[k])
                a2.append(None)
                origin.append(r)
        if i < len(texts):
            t2.append(texts[i])
            a2.append(al[i])
            origin.append(None)
    return t2, a2, origin


def fuse_with_repeats(logp: np.ndarray, texts: list[str], dictionary: dict[str, int], sec_per_frame: float,
                      heard: list[dict] | None = None, also: list | None = None, other: list[dict] | None = None,
                      info: dict | None = None) -> tuple[list[str], list, list[bool]]:
    """``fuse``, then the left-out repeats written in and the whole aligned again: (texts, rows, repeat) where
    repeat marks the copied lines. A repeat's copies are kept only when the second alignment lays them all in
    their stretch and the model makes them out there (REPEAT_MIN_SCORE; REPEAT_SURE_SCORE when ``other``, the
    lead vocal's hearing, has no such stretch: Whisper can make a repeat up over an instrumental); else they are
    taken out again. info gains ``repeats``: the copied lines kept."""
    info = {} if info is None else info
    rows = fuse(logp, texts, dictionary, sec_per_frame, heard, info=info, also=also)
    info["repeats"] = 0
    found = left_out_repeats(texts, rows, heard, other) if heard else []
    if not found:
        return list(texts), rows, [False] * len(texts)
    t2, a2, origin = with_repeats(texts, also, found)
    again = fuse(logp, t2, dictionary, sec_per_frame, heard, also=a2)
    good: dict[int, bool] = {}
    for r in found:
        mine = [row for row, o in zip(again, origin) if o is r]
        spans = [line_span(row) for row in mine]
        scores = [w["score"] for row in mine for w in row or [] if w]
        good[id(r)] = bool(scores) and all(v is not None and r["from"] - 2.0 <= v[0] <= r["to"] + 2.0 for v in spans) \
            and float(np.mean(scores)) >= (REPEAT_MIN_SCORE if r["confirmed"] else REPEAT_SURE_SCORE)
    keep = [o is None or good[id(o)] for o in origin]
    info["repeats"] = sum(1 for k, o in zip(keep, origin) if k and o is not None)
    if not info["repeats"]:
        return list(texts), rows, [False] * len(texts)
    return ([t for t, k in zip(t2, keep) if k], [r for r, k in zip(again, keep) if k],
            [o is not None for o, k in zip(origin, keep) if k])
