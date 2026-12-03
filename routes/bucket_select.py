"""Which of a bucket's pictures a selecting command may choose from (owner, 30 Nov).

Two things narrow the choice, both read from each picture's sidecar:

- **A tag** (optional, given by the command): only pictures carrying it (the sidecar's ``tags``: the AI's words, a
  person's, and the ones a schedule's ``generate`` gave with ``tags``; docs/ART_TAGS.md). With a tag the choice is
  from the whole bucket in its own order; without one it is the bucket's favourites, as it always was.
- **A day** (optional, given by the command: ``today``, ``yesterday``, ``latest`` (the newest day that has any, e.g. a
  day's set made at 06:00 is still the one before then) or a date): only pictures made that day, by the
  sidecar's ``when_generated`` (a copy keeps its original's), else the file's own time. Like a tag, the choice is then
  from the whole bucket in its own order, so a screen's day needs no list (owner, 1 Dec: "the whole point of adding
  date tags is that we can use them by default for all generated pictures ... it's just scoped").
- **A showing window** (optional, on the picture): ``show_from`` and ``show_until`` in its sidecar. Outside it the
  picture isn't chosen. A date ("2026-12-03") is that whole day; a date and time is to the minute, in this machine's
  time unless it carries its own offset. A bound that is there but can't be read keeps the picture out (a promotion
  with a mistyped end must not run for ever) and is logged once.

Sidecars are read once and again only when they change (their mtime and size), so a turn over a bucket of a few
thousand costs a stat each, not a parse."""
from __future__ import annotations

import json
import os
from datetime import date, datetime, time as dtime
from pathlib import Path
from typing import Optional

from routes.utils import seq_to_filenames, sidecar_path
from utils.logger import warning

FROM, UNTIL = "show_from", "show_until"
_ABSENT = {"", "none", "null"}          # what a template leaves behind when the value wasn't there
_BAD = object()                         # a bound that is there but can't be read
_cache: dict[str, tuple[tuple[int, int], tuple]] = {}    # sidecar path -> ((mtime_ns, size), (tags, from, until, made))
_warned: set[str] = set()


def normalise_tag(word) -> str:
    from routes.art_tags.lexicon import normalise
    return normalise(word) or ""


def parse_when(value, end: bool = False):
    """A bound as a naive local datetime; None when it isn't set; _BAD when it is set but unreadable. A bare date is
    the start of that day, or with ``end`` its last moment."""
    if value is None:
        return None
    if isinstance(value, datetime):
        dt = value
    elif isinstance(value, date):
        return datetime.combine(value, dtime.max if end else dtime.min)
    else:
        text = str(value).strip()
        if text.lower() in _ABSENT:
            return None
        try:
            if len(text) == 10:
                return datetime.combine(date.fromisoformat(text), dtime.max if end else dtime.min)
            dt = datetime.fromisoformat(text.replace("Z", "+00:00") if text.endswith(("Z", "z")) else text)
        except ValueError:
            return _BAD
    if dt.tzinfo is not None:
        dt = dt.astimezone().replace(tzinfo=None)
    return dt


def in_window(show_from, show_until, now: datetime) -> bool:
    start, end = parse_when(show_from), parse_when(show_until, end=True)
    if start is _BAD or end is _BAD:
        return False
    return (start is None or start <= now) and (end is None or now <= end)


def resolve_day(value, now: Optional[datetime] = None) -> Optional[str]:
    """A command's day as YYYY-MM-DD: "today", "yesterday", or a date (a date and time counts as its day). None when
    it isn't set or can't be read."""
    if value is None:
        return None
    text = str(value).strip().lower()
    if text in _ABSENT:
        return None
    today = (now or datetime.now()).date()
    if text == "today":
        return today.isoformat()
    if text == "yesterday":
        return date.fromordinal(today.toordinal() - 1).isoformat()
    if text == "latest":
        return "latest"
    try:
        return date.fromisoformat(text[:10]).isoformat()
    except ValueError:
        return None


def _made_day(d: dict, media: Path) -> Optional[str]:
    """The day a picture was made: its sidecar's when_generated, else the file's own time."""
    w = d.get("when_generated")
    if isinstance(w, str) and len(w) >= 10:
        try:
            return date.fromisoformat(w[:10]).isoformat()
        except ValueError:
            pass
    try:
        return datetime.fromtimestamp(os.stat(media).st_mtime).date().isoformat()
    except OSError:
        return None


def _facts(media: Path) -> tuple:
    """(tags, show_from, show_until, made) of a picture, from its sidecar (made: the day it was made, YYYY-MM-DD);
    ((), None, None, its file's day) when it has no sidecar."""
    p = sidecar_path(media)
    try:
        st = os.stat(p)
    except OSError:
        _cache.pop(str(p), None)
        return (), None, None, _made_day({}, media)
    key = (st.st_mtime_ns, st.st_size)
    hit = _cache.get(str(p))
    if hit is None or hit[0] != key:
        try:
            d = json.loads(p.read_text("utf-8"))
        except (OSError, ValueError):
            d = {}
        d = d if isinstance(d, dict) else {}
        tags = tuple(t for t in (d.get("tags") or []) if isinstance(t, str)) if isinstance(d.get("tags"), list) else ()
        hit = (key, (tags, d.get(FROM), d.get(UNTIL), _made_day(d, media)))
        _cache[str(p)] = hit
    return hit[1]


def window(media: Path) -> tuple:
    """A picture's (show_from, show_until) as its sidecar gives them."""
    _, start, end, _ = _facts(media)
    return start, end


def _newest(folder: Path, names, tag: str) -> Optional[str]:
    days = [m for n in names if isinstance(n, str) and not n.endswith(".json")
            for t, _, _, m in [_facts(folder / n)] if m and (not tag or tag in t)]
    return max(days) if days else None


def pool_days(bucket: str, tag: Optional[str] = None) -> Optional[str]:
    """The newest day among a bucket's pictures (with the tag, if given): what `latest` means there."""
    from routes.bucket_api import bucket_path
    from routes.bucketer import ALLOWED_EXT
    folder = bucket_path(bucket)
    names = sorted(f.name for f in folder.iterdir() if f.is_file() and f.suffix.lower() in ALLOWED_EXT)
    return _newest(folder, names, normalise_tag(tag) if tag else "")


def pool(bucket: str, tag: Optional[str] = None, now: Optional[datetime] = None, day: Optional[str] = None) -> dict:
    """The pictures of ``bucket`` a command may choose from now, in order.

    {"files": [...], "candidates": n} where candidates counts the pictures before their windows were applied (the
    favourites, or with a tag every picture carrying it): 0 means there was nothing to choose from at all."""
    from routes.bucket_api import bucket_path, load_meta      # as display_from_bucket reads them
    now = now or datetime.now()
    meta = load_meta(bucket)
    folder = bucket_path(bucket)
    tag = normalise_tag(tag) if tag else ""
    day = resolve_day(day, now)
    if tag or day:
        # every picture in the folder, oldest first by name (made time): a screen's list doesn't hold what its
        # schedule shows (1 Dec: none of north's day set was on it), and a scope needs no list (owner, 1 Dec)
        from routes.bucketer import ALLOWED_EXT
        names = sorted(f.name for f in folder.iterdir() if f.is_file() and f.suffix.lower() in ALLOWED_EXT)
    else:
        names = list(dict.fromkeys(meta.get("favorites") or []))
    if day == "latest":   # the newest day among the pictures the tag allows
        day = _newest(folder, names, tag)
        if not day:
            return {"files": [], "candidates": 0}
    files, candidates = [], 0
    for name in names:
        if not isinstance(name, str) or name.endswith(".json"):
            continue
        tags, start, end, made = _facts(folder / name)
        if tag and tag not in tags:
            continue
        if day and made != day:
            continue
        candidates += 1
        if in_window(start, end, now):
            files.append(name)
        elif parse_when(start) is _BAD or parse_when(end, end=True) is _BAD:
            where = f"{bucket}/{name}"
            if where not in _warned:
                _warned.add(where)
                warning(f"{where}: its showing window can't be read ({FROM}={start!r}, {UNTIL}={end!r}); not shown")
    return {"files": files, "candidates": candidates}


# ---------------------------------------------------------------- fair shares (owner, 3 Dec)
# "Fair" (a display mode) shares a screen's airtime among the pictures in the pool, by weight, instead of a dice roll:
# Random let one card come up eight times in a day and another never (owner, 3 Dec: "I keep seeing the november
# results, but not the others"). It is stride scheduling: each picture has a pass, the lowest goes up next and its pass
# then moves on by 1 / its weight, so over a day each picture's showings are in proportion to its weight. One that
# joins the pool starts level with the lowest there (a new card doesn't take every slot until it has caught up, and
# one that has been up for days has no head start). Ties go to the one shown longest ago, then in made order.
#
# A picture's weight is 1 + the square root of its votes: votes are kept per tag (VOTES; the events door writes an
# item's Slack thumbs under its id tag, which every version of its card carries), so 4 votes is three times the
# airtime of none and 9 is four times; a popular card gets more, never all of it.

import math
import threading

_share_lock = threading.Lock()


def _state_file(name: str) -> Path:
    import smconfig
    return Path(smconfig.state(name))


def _read(name: str) -> dict:
    try:
        d = json.loads(_state_file(name).read_text("utf-8"))
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def _write(name: str, data: dict) -> None:
    p = _state_file(name)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_name(f".{p.name}.tmp")
    tmp.write_text(json.dumps(data, indent=1, sort_keys=True), "utf-8")
    tmp.replace(p)


def set_votes(tag: str, votes: int) -> None:
    """An item's votes, under its tag (normalised as the sidecars carry it)."""
    tag = normalise_tag(tag)
    if not tag:
        return
    with _share_lock:
        d = _read("votes.json")
        if votes:
            d[tag] = int(votes)
        else:
            d.pop(tag, None)
        _write("votes.json", d)


def weight(tags) -> float:
    votes = _read("votes.json")
    best = max([int(votes.get(t) or 0) for t in tags or ()] or [0])
    return 1.0 + math.sqrt(max(0, best))


def _passes(ledger: dict, files) -> dict:
    known = [ledger[f]["pass"] for f in files if isinstance(ledger.get(f), dict)]
    floor = min(known) if known else 0.0
    return {f: max(floor, ledger[f]["pass"]) if isinstance(ledger.get(f), dict) else floor for f in files}


def fair_pick(screen: str, files: list, ledger: Optional[dict] = None) -> Optional[str]:
    """Which of `files` (in made order) the screen's fair share puts up next. Changes nothing. `ledger`: a sandbox's
    own (the replay's), else the screen's."""
    if not files:
        return None
    if ledger is None:
        ledger = _read("shares.json").get(screen) or {}
    passes = _passes(ledger, files)
    order = {f: i for i, f in enumerate(files)}
    return min(files, key=lambda f: (round(passes[f], 9), (ledger.get(f) or {}).get("last") or "", order[f]))


def fair_advance(ledger: dict, files: list, shown: str, folder: Path) -> dict:
    """The ledger after `shown` (one of `files`, the pool it was chosen from) went up. A new dict."""
    ledger = {f: dict(v) for f, v in (ledger or {}).items() if isinstance(v, dict)}
    passes = _passes(ledger, files)
    for f in files:                # each one in the pool takes its place now, so the ones not shown yet keep theirs
        ledger.setdefault(f, {"n": 0, "last": None})["pass"] = passes[f]
    mine = ledger.get(shown) or {}
    ledger[shown] = {"pass": passes.get(shown, 0.0) + 1.0 / weight(_facts(folder / shown)[0]),
                     "n": int(mine.get("n") or 0) + 1, "last": datetime.now().isoformat(timespec="seconds")}
    return ledger


def fair_shown(screen: str, files: list, shown: str, folder: Path) -> None:
    """Note that `shown` (one of `files`, the pool it was chosen from) went up on the screen."""
    with _share_lock:
        all_ = _read("shares.json")
        ledger = fair_advance(all_.get(screen) or {}, files, shown, folder)
        # forget pictures that are gone from the folder
        all_[screen] = {f: v for f, v in ledger.items() if (folder / f).exists() or f in files}
        _write("shares.json", all_)


def walk_state(screen: str) -> dict:
    """Where a screen's Next / Previous walk with cards is (publisher._walk_with_cards)."""
    d = _read("walk.json").get(screen)
    return d if isinstance(d, dict) else {}


def set_walk_state(screen: str, state: dict) -> None:
    with _share_lock:
        d = _read("walk.json")
        d[screen] = state
        _write("walk.json", d)
