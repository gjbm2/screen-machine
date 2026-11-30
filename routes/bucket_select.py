"""Which of a bucket's pictures a selecting command may choose from (owner, 30 Nov).

Two things narrow the choice, both read from each picture's sidecar:

- **A tag** (optional, given by the command): only pictures carrying it (the sidecar's ``tags``: the AI's words, a
  person's, and the ones a schedule's ``generate`` gave with ``tags``; docs/ART_TAGS.md). With a tag the choice is
  from the whole bucket in its own order; without one it is the bucket's favourites, as it always was.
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
_cache: dict[str, tuple[tuple[int, int], tuple]] = {}    # sidecar path -> ((mtime_ns, size), (tags, from, until))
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


def _facts(media: Path) -> tuple:
    """(tags, show_from, show_until) of a picture, from its sidecar; ((), None, None) when it has none."""
    p = sidecar_path(media)
    try:
        st = os.stat(p)
    except OSError:
        _cache.pop(str(p), None)
        return (), None, None
    key = (st.st_mtime_ns, st.st_size)
    hit = _cache.get(str(p))
    if hit is None or hit[0] != key:
        try:
            d = json.loads(p.read_text("utf-8"))
        except (OSError, ValueError):
            d = {}
        d = d if isinstance(d, dict) else {}
        tags = tuple(t for t in (d.get("tags") or []) if isinstance(t, str)) if isinstance(d.get("tags"), list) else ()
        hit = (key, (tags, d.get(FROM), d.get(UNTIL)))
        _cache[str(p)] = hit
    return hit[1]


def window(media: Path) -> tuple:
    """A picture's (show_from, show_until) as its sidecar gives them."""
    _, start, end = _facts(media)
    return start, end


def pool(bucket: str, tag: Optional[str] = None, now: Optional[datetime] = None) -> dict:
    """The pictures of ``bucket`` a command may choose from now, in order.

    {"files": [...], "candidates": n} where candidates counts the pictures before their windows were applied (the
    favourites, or with a tag every picture carrying it): 0 means there was nothing to choose from at all."""
    from routes.bucket_api import bucket_path, load_meta      # as display_from_bucket reads them
    now = now or datetime.now()
    meta = load_meta(bucket)
    folder = bucket_path(bucket)
    tag = normalise_tag(tag) if tag else ""
    names = seq_to_filenames(meta.get("sequence") or []) if tag else list(meta.get("favorites") or [])
    files, candidates = [], 0
    for name in names:
        if not isinstance(name, str) or name.endswith(".json"):
            continue
        tags, start, end = _facts(folder / name)
        if tag and tag not in tags:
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
