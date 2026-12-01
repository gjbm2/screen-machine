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
