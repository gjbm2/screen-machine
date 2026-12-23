#!/usr/bin/env python3
"""tools/karaoke/import_set.py: the karaoke song sets into the library, overnight (docs/KARAOKE.md "Song sets").

A set is a file in config/karaoke/sets/: {name, tag, sources, songs: [{artist, title, seen_in}]}. This puts each of a
set's songs into the library through the running app's own API on this machine, exactly as a person would on the
Karaoke page (search, pick the song, "Library only": never queued, never played), gives each the set's tag, and
refers each for the careful pass over its lyrics as soon as it is ready.

    import_set.py --dry-run [set ...]   resolve every song (the search, the lyrics on LRCLIB; --youtube: the
                                        recording too); nothing is requested. What resolved is kept for the import.
    import_set.py [set ...]             the import (every set when none is named)

- Only a few of its songs wait to be prepared at a time (--waiting, 2): the worker takes a song someone queued to sing
  before any of them (store.next_job), so a singer waits for at most the one song the worker is on.
- Each song is referred for the careful pass as soon as it is ready, --refine-waiting (3) of them waiting at a time, so
  stopping this stops the careful passes too. Where the deployment gives the careful pass a GPU of its own
  (host.karaoke_careful_gpu) they run beside the import; else the worker runs one only when no song waits to be
  prepared, so they come after the last song is ready.
- It can be stopped and started again: what it has done is in ~/.local/state/screen-machine/karaoke/import_sets.json,
  and the library itself says the rest. A song the library has is only tagged. A failed song is retried once.
- One line per song as it becomes ready (how long it waited, how long it took), and a report at the end (and when
  stopped) in ~/.cache/sm-overnight/: ready, failed and why, the careful pass kept or declined, each song's seconds.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import signal
import statistics
import sys
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any, Callable

REPO = Path(__file__).resolve().parents[2]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

import smconfig  # noqa: E402

WORKING = ("queued", "fetching", "lyrics", "separating")
REFINE_OPEN = ("waiting", "working")
#: The careful pass's outcomes as the report words them (song.refine.state).
REFINE_WORDS = {"done": "kept", "no_better": "declined", "failed": "failed", "undone": "undone by a person",
                "cancelled": "cancelled by a person"}
SMALL = {"the", "and", "feat", "ft", "with", "featuring", "cast", "original", "motion", "picture", "soundtrack"}


def sets_dir() -> Path:
    return smconfig.shared("karaoke", "sets")


def state_file() -> Path:
    return smconfig.state("karaoke", "import_sets.json")


def resolved_file() -> Path:
    return smconfig.state("karaoke", "import_sets.resolved.json")


def report_dir() -> Path:
    return Path("~/.cache/sm-overnight").expanduser()


# ---------------------------------------------------------------- names
def norm(s: str | None) -> str:
    """As routes/karaoke/store.norm: for matching, never shown."""
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", " ", s).strip()


def song_key(artist: str | None, title: str | None) -> str:
    return f"{norm(artist)}|{norm(title)}"


def same_key(a: str, b: str) -> bool:
    """As store._same_key: the same title, the artist's words in any order."""
    (aa, at), (ba, bt) = a.split("|", 1), b.split("|", 1)
    return at == bt and sorted(aa.split()) == sorted(ba.split())


def _base(title: str) -> str:
    """A title without its brackets ("Mambo No. 5 (A Little Bit Of...)" -> "mambo no 5"); itself when that is all."""
    return norm(re.sub(r"\([^)]*\)|\[[^\]]*\]", " ", title or "")) or norm(title)


def title_fits(got: str, want: str) -> bool:
    return bool(norm(got)) and (norm(got) == norm(want) or _base(got) == _base(want))


def artist_fits(got: str, want: str) -> bool:
    """The same act: one name within the other, or a word of substance shared ("Lady Gaga" is "Lady Gaga & Bradley
    Cooper"; "Glee Cast" is not Journey)."""
    g, w = norm(got), norm(want)
    if not g or not w:
        return False
    if g in w or w in g:
        return True
    return bool((set(g.split()) - SMALL) & (set(w.split()) - SMALL))


#: In a row's title and not in the song's: another recording of it ("Love On Top (Homecoming Live)").
OTHER_TAKES = ("live", "remix", "acoustic", "karaoke", "instrumental", "demo", "reprise", "unplugged", "stripped",
               "session", "sessions", "orchestral", "cappella", "acapella", "medley", "mashup", "rehearsal", "spanish",
               "extended", "club", "recorded", "interpretation")
LENGTH_NEAR_S = 20          # as the worker's own tolerance for the YouTube recording (sources.best_video)


def other_take(got: str, want: str) -> bool:
    extra = set(norm(got).split()) - set(norm(want).split())
    return any(w in extra for w in OTHER_TAKES)


def pick(rows: list[dict], artist: str, title: str, duration: float | None = None) -> dict | None:
    """The search row a person would pick for the song: the first (best) one with its title and its artist, not
    another take of it. With the song's length given (the set's ``duration``: the well-known recording's, where the
    catalogues' first row is another edit), the row nearest it, and that length is what is asked for: the worker
    finds the lyrics and the recording by it."""
    fits = [r for r in rows if title_fits(r.get("title") or "", title) and artist_fits(r.get("artist") or "", artist)
            and not other_take(r.get("title") or "", title)]
    if not fits:
        return None
    if duration:
        near = [r for r in fits if r.get("duration") and abs(r["duration"] - duration) <= LENGTH_NEAR_S]
        return {**(min(near, key=lambda r: abs(r["duration"] - duration)) if near else fits[0]), "duration": duration}
    return fits[0]


# ---------------------------------------------------------------- the sets
def load_sets(names: list[str]) -> list[dict]:
    """The named sets (a file's stem, or a path), or every one in config/karaoke/sets/."""
    files = []
    for n in names:
        p = Path(n)
        files.append(p if p.suffix == ".json" and p.is_file() else sets_dir() / f"{n}.json")
    if not names:
        files = sorted(sets_dir().glob("*.json"))
    out = []
    for f in files:
        try:
            d = json.loads(f.read_text())
        except OSError:
            raise SystemExit(f"No such set: {f} (the sets: {', '.join(p.stem for p in sorted(sets_dir().glob('*.json')))})")
        if not d.get("tag") or not isinstance(d.get("songs"), list):
            raise SystemExit(f"{f}: a set needs a tag and songs.")
        out.append({**d, "id": f.stem})
    return out


def plan(sets: list[dict]) -> list[dict]:
    """Every song wanted, once: {key, artist, title, tags, sets}, the sets taken in turn (the first of each, then the
    second of each), so each set's best-known songs are ready first; a song in two sets gets both tags."""
    out: dict[str, dict] = {}
    for i in range(max((len(s["songs"]) for s in sets), default=0)):
        for s in sets:
            if i >= len(s["songs"]):
                continue
            x = s["songs"][i]
            key = song_key(x["artist"], x["title"])
            w = out.setdefault(key, {"key": key, "artist": x["artist"], "title": x["title"], "tags": [], "sets": [],
                                     "find": x.get("find"), "duration": x.get("duration")})
            if s["tag"] not in w["tags"]:
                w["tags"].append(s["tag"])
                w["sets"].append(s["id"])
    return list(out.values())


# ---------------------------------------------------------------- the app's API
class Api:
    def __init__(self, base: str):
        self.base = base.rstrip("/") + "/api/karaoke"

    def call(self, method: str, path: str, body: Any = None, timeout: float = 40) -> tuple[int, Any]:
        """-> (HTTP status, the JSON body or None). Raises OSError when the app doesn't answer."""
        data = json.dumps(body).encode() if body is not None else None
        req = urllib.request.Request(self.base + path, data=data, method=method,
                                     headers={"Content-Type": "application/json"} if data is not None else {})
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.status, json.load(r)
        except urllib.error.HTTPError as e:
            try:
                return e.code, json.loads(e.read().decode("utf-8", "replace"))
            except ValueError:
                return e.code, None

    def songs(self) -> dict[str, dict]:
        code, d = self.call("GET", "/state")
        if code != 200 or not isinstance(d, dict):
            raise OSError(f"/state answered {code}")
        return {s["id"]: s for s in d.get("songs") or []}

    def search(self, q: str, limit: int = 12) -> list[dict]:
        code, d = self.call("GET", f"/search?q={urllib.parse.quote(q)}&limit={limit}")
        if code != 200:
            raise OSError((d or {}).get("error") or f"the search answered {code}")
        return d.get("results") or []

    def knows_tags(self) -> bool:
        """The running app has the songs' own tags (a Flask started since they were added)."""
        code, d = self.call("POST", "/songs/k0000000000/tags", {"add": []})
        return code == 404 and isinstance(d, dict) and "No such song" in str(d.get("error"))


def resolve(api: Api, want: dict, pause: Callable[[float], None] = time.sleep) -> tuple[dict | None, str]:
    """The song as the page's search finds it: (row, the text that found it); (None, why not)."""
    first = re.split(r"\s*(?:&|,| feat\.? | ft\.? | with )\s*", want["artist"])[0]
    tries = [want["find"]] if want.get("find") else []
    tries += [f"{want['artist']} {want['title']}", f"{first} {want['title']}", f"{want['title']} {first}"]
    seen, last = set(), "the search has no such song"
    for q in tries:
        if not q or q in seen:
            continue
        seen.add(q)
        try:
            rows = api.search(q)
        except OSError as e:
            last = f"the search failed: {e}"
            rows = []
        row = pick(rows, want["artist"], want["title"], want.get("duration"))
        if row:
            return row, q
        if rows:
            last = "the search's songs: " + "; ".join(f"{r.get('artist')} – {r.get('title')}" for r in rows[:3])
        pause(1.0)
    return None, last


FACTS = ("genre", "year", "rank", "art", "album")


def request_body(row: dict, tags: list[str]) -> dict:
    """As the page's Library only: who and what, the search's facts, and the set's tag; no queue."""
    return {"artist": row.get("artist") or "", "title": row.get("title") or "", "duration": row.get("duration"),
            **{k: row[k] for k in FACTS if row.get(k) is not None}, "tags": tags}


# ---------------------------------------------------------------- what it has done
class Kept:
    """A JSON file of {key: {...}}, written straight back (atomic)."""

    def __init__(self, path: Path):
        self.path = path
        try:
            d = json.loads(path.read_text())
        except (OSError, ValueError):
            d = {}
        self.songs: dict[str, dict] = d.get("songs") if isinstance(d.get("songs"), dict) else {}

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps({"version": 1, "songs": self.songs}, indent=1, ensure_ascii=False))
        os.replace(tmp, self.path)


def clock(t: float | None) -> str:
    return time.strftime("%H:%M:%S", time.localtime(t or time.time()))


def mmss(s: float | None) -> str:
    return f"{int(s // 60)}:{int(s % 60):02d}" if s else "?"


class Importer:
    def __init__(self, api: Api, wanted: list[dict], kept: Kept, resolved: Kept, *, waiting: int = 2,
                 refine: bool = True, refine_waiting: int = 3, retry_failed: bool = False, fresh: bool = False,
                 log: Callable[[str], None] = print, now: Callable[[], float] = time.time,
                 pause: Callable[[float], None] = time.sleep):
        self.api, self.wanted, self.kept, self.resolved = api, wanted, kept, resolved
        self.waiting, self.refine, self.refine_waiting = max(1, waiting), refine, max(1, refine_waiting)
        self.retry_failed, self.fresh = retry_failed, fresh
        self.log, self.now, self.pause = log, now, pause
        self.feeding = True                              # False: nothing new is asked for (stopping, --until)
        self.started = now()
        for e in kept.songs.values():                    # --retry-failed gives each failed song one go a run
            e.pop("again", None)

    # -- one song's record
    def rec(self, w: dict) -> dict:
        e = self.kept.songs.setdefault(w["key"], {})
        e.update(artist=w["artist"], title=w["title"], tags=w["tags"])
        return e

    def _name(self, w: dict, s: dict | None = None) -> str:
        a, t = ((s or {}).get("artist") or w["artist"]), ((s or {}).get("title") or w["title"])
        return f"[{', '.join(w['tags'])}] {a} – {t}"

    def _in_library(self, lib: dict[str, dict], w: dict, e: dict) -> dict | None:
        """The library's own song for this one: by the id it was given, else by its names (the set's, the search's),
        else the same title by the same act as the search would match them ("Lady Gaga" for "Lady Gaga & Bradley
        Cooper": also the song a request of ours was merged into)."""
        s = lib.get(e.get("song_id") or "")
        if s is not None:
            return s
        names = [(w["artist"], w["title"])] + ([(e["row"].get("artist") or "", e["row"].get("title") or "")] if e.get("row") else [])
        live = [s for s in lib.values() if s.get("status") != "failed"]
        for s in live:
            if any(same_key(song_key(s.get("artist"), s.get("title")), song_key(a, t)) for a, t in names):
                return s
        for s in live:
            if any(title_fits(s.get("title") or "", t) and artist_fits(s.get("artist") or "", a)
                   and not other_take(s.get("title") or "", t) for a, t in names):
                return s
        return None

    def _tag(self, s: dict, w: dict) -> None:
        missing = [t for t in w["tags"] if t.lower() not in [x.lower() for x in s.get("tags") or []]]
        if missing:
            self.api.call("POST", f"/songs/{s['id']}/tags", {"add": missing})

    # -- one look at the library, and what follows from it; True when there is nothing left to do
    def step(self) -> bool:
        lib = self.api.songs()
        in_flight, pending = 0, []
        for w in self.wanted:
            e = self.rec(w)
            if e.get("final") in ("failed", "removed", "unresolved"):
                if not self.retry_failed or e["final"] == "removed" or e.get("again"):
                    continue
                # --retry-failed, once a run: a failed song still in the library is retried there; else from the top
                there = (lib.get(e.get("song_id") or "") or {}).get("status") == "failed"
                for k in ("final", "error") + (() if there else ("song_id", "requested_at")):
                    e.pop(k, None)
                e.update(tries=1, again=True)
            s = self._in_library(lib, w, e)
            if s is None and e.get("song_id"):
                # It went: merged into the song it turned out to be (found above by name at the next look, when the
                # search's names fit), or a person removed it. Not asked for again.
                e.update(final="removed", error="It is no longer in the library (removed, or it was another song).")
                self.log(f"{clock(self.now())} gone    {self._name(w)}")
                continue
            if s is None:
                pending.append(w)
                continue
            if not e.get("song_id") or e["song_id"] != s["id"]:
                e.update(song_id=s["id"], had=not e.get("requested_at"))
            self._tag(s, w)
            st = s.get("status")
            if st in WORKING:
                in_flight += 1
                if st != "queued" and not e.get("started_at"):
                    e["started_at"] = self.now()
            elif st == "ready" and e.get("final") != "ready":
                self._ready(w, e, s)
            elif st == "failed":
                self._failed(w, e, s)
                in_flight += 1 if e.get("final") != "failed" else 0
        while self.feeding and pending and in_flight < self.waiting:
            if self._request(pending.pop(0)):
                in_flight += 1
        left = in_flight + (len(pending) if self.feeding else 0)
        if self.refine:                                  # each ready song's careful pass, a few waiting at a time
            left += self._careful(lib)
        self.kept.save()
        return left == 0

    def _request(self, w: dict) -> bool:
        """Ask for the song (Library only). True when a new song now waits to be prepared."""
        e = self.rec(w)
        before = self.resolved.songs.get(w["key"]) or {}
        row = before.get("row") if not self.fresh and before.get("want") == asked_as(w) else None
        if not row:
            row, how = resolve(self.api, w, self.pause)
            if not row:
                e.update(final="unresolved", error=how)
                self.log(f"{clock(self.now())} no such {self._name(w)}: {how}")
                return False
        code, d = self.api.call("POST", "/requests", request_body(row, w["tags"]))
        if code != 200 or not (d or {}).get("song_id"):
            e.update(final="failed", error=f"The request was refused ({code}): {(d or {}).get('error')}")
            self.log(f"{clock(self.now())} refused {self._name(w)}: {e['error']}")
            return False
        e.update(song_id=d["song_id"], row={k: row.get(k) for k in ("artist", "title", "duration", *FACTS)})
        if d.get("existing"):                            # the library had it under the search's names: only tagged
            e["had"] = True
            return False
        e.update(requested_at=self.now(), had=False, tries=1)
        e.pop("started_at", None)
        return True

    def _ready(self, w: dict, e: dict, s: dict) -> None:
        lyr = s.get("lyrics") or {}
        e.update(final="ready", ready_at=s.get("ready_at"), audio_s=s.get("audio_s"),
                 lyrics=f"{lyr.get('kind') or 'none'} {lyr.get('lines') or 0}")
        e.pop("error", None)
        if e.get("had") or not e.get("requested_at"):
            self.log(f"{clock(self.now())} had     {self._name(w, s)} ({s['id']})")
            return
        ready = float(s.get("ready_at") or self.now())
        if e.get("started_at"):                          # seen to begin (to the nearest look: --poll)
            e["wait_s"] = round(max(0.0, e["started_at"] - e["requested_at"]), 1)
            e["prep_s"] = round(max(0.0, ready - e["started_at"]), 1)
            took = f"waited {e['wait_s']:.0f} s, prepared in {e['prep_s']:.0f} s"
        else:                                            # prepared while this wasn't running: no timing of its own
            took = f"ready {max(0.0, ready - e['requested_at']):.0f} s after it was asked for (not timed)"
        self.log(f"{clock(ready)} ready   {self._name(w, s)} ({s['id']}): {took}, {mmss(s.get('audio_s'))}, "
                 f"lyrics {e['lyrics']}" + (", second try" if (e.get("tries") or 1) > 1 else ""))

    def _failed(self, w: dict, e: dict, s: dict) -> None:
        why = s.get("error") or "it didn't work"
        if not e.get("requested_at"):                    # failed before this ever asked for it: one try of our own
            e.update(requested_at=self.now(), tries=0, had=False)
        if (e.get("tries") or 1) < 2 and self.feeding:
            code, _ = self.api.call("POST", f"/songs/{s['id']}/retry", {})
            if code == 200:
                e.update(tries=2, first_error=why, requested_at=self.now())
                e.pop("started_at", None)
                self.log(f"{clock(self.now())} again   {self._name(w, s)} ({s['id']}): {why}")
                return
        if (e.get("tries") or 1) >= 2 or not self.feeding:
            e.update(final="failed", error=why)
            self.log(f"{clock(self.now())} FAILED  {self._name(w, s)} ({s['id']}): {why}")

    def _careful(self, lib: dict[str, dict]) -> int:
        """The careful pass over each ready song's lyrics, a few waiting at a time; -> how many are still to finish."""
        open_n, todo = 0, []
        for w in self.wanted:
            e = self.rec(w)
            s = lib.get(e.get("song_id") or "")
            if e.get("final") != "ready" or s is None or s.get("status") != "ready":
                continue
            r = s.get("refine") or {}
            state = r.get("state")
            if state in REFINE_OPEN:
                open_n += 1
                continue
            if state in ("done", "no_better", "undone", "cancelled") or (state == "failed" and (e.get("careful_asks") or 0) >= 2):
                if e.get("careful") != state:
                    ag = r.get("agreement") or {}
                    e.update(careful=state, careful_s=r.get("seconds"), careful_share=ag.get("share"),
                             careful_error=r.get("error") if state == "failed" else None)
                    self.log(f"{clock(self.now())} careful {self._name(w, s)} ({s['id']}): {REFINE_WORDS[state]}"
                             + (f", {r['seconds']:.0f} s" if isinstance(r.get("seconds"), (int, float)) else "")
                             + (f", {ag['share']:.0%} of its heard lines agree" if isinstance(ag.get("share"), (int, float)) else "")
                             + (f": {r.get('error')}" if state == "failed" else ""))
                continue
            lyr = s.get("lyrics") or {}
            if lyr.get("kind") != "synced" or not lyr.get("lines"):
                e["careful"] = "no timed lyrics"
                continue
            todo.append((w, e, s))
        asked = 0
        for w, e, s in todo:
            if not self.feeding or open_n >= self.refine_waiting:
                break
            asked += 1
            code, d = self.api.call("POST", f"/songs/{s['id']}/refine", {"note": "song set import: second pass"})
            if code == 200:
                e["careful_asks"] = (e.get("careful_asks") or 0) + 1
                open_n += 1
            else:
                e.update(careful="failed", careful_error=f"refused ({code}): {(d or {}).get('error')}", careful_asks=2)
        return open_n + (len(todo) - asked if self.feeding else 0)

    # -- the report
    def report(self, stopped: str | None = None) -> dict:
        rows = []
        for w in self.wanted:
            e = self.kept.songs.get(w["key"]) or {}
            rows.append({"sets": w["sets"], "tags": w["tags"], "artist": w["artist"], "title": w["title"],
                         **{k: e.get(k) for k in ("song_id", "final", "had", "error", "first_error", "tries", "wait_s",
                                                  "prep_s", "audio_s", "lyrics", "careful", "careful_s",
                                                  "careful_share", "careful_error")}})
        prep = [r["prep_s"] for r in rows if isinstance(r.get("prep_s"), (int, float))]
        count = lambda f: sum(1 for r in rows if f(r))   # noqa: E731
        return {
            "at": time.strftime("%Y-%m-%d %H:%M:%S"), "stopped": stopped, "ran_s": round(self.now() - self.started),
            "songs": len(rows),
            "ready": count(lambda r: r["final"] == "ready"),
            "ready_new": count(lambda r: r["final"] == "ready" and not r["had"]),
            "had": count(lambda r: r["final"] == "ready" and r["had"]),
            "failed": [{k: r[k] for k in ("artist", "title", "song_id", "error", "first_error")}
                       for r in rows if r["final"] in ("failed", "unresolved", "removed")],
            "not_done": count(lambda r: not r["final"]),
            "careful": {"kept": count(lambda r: r["careful"] == "done"),
                        "declined": count(lambda r: r["careful"] == "no_better"),
                        "failed": count(lambda r: r["careful"] == "failed"),
                        "no_timed_lyrics": count(lambda r: r["careful"] == "no timed lyrics"),
                        "by_a_person": count(lambda r: r["careful"] in ("undone", "cancelled")),
                        "not_done": count(lambda r: r["final"] == "ready" and not r["careful"])},
            "prep_s": ({"n": len(prep), "median": round(statistics.median(prep), 1), "mean": round(statistics.fmean(prep), 1),
                        "max": max(prep), "total": round(sum(prep))} if prep else None),
            "rows": rows}


def report_text(r: dict) -> str:
    c = r["careful"]
    out = [f"Karaoke song sets, {r['at']}" + (f" (stopped: {r['stopped']})" if r["stopped"] else ""),
           f"{r['songs']} songs: {r['ready']} ready ({r['ready_new']} prepared now, {r['had']} the library had), "
           f"{len(r['failed'])} failed, {r['not_done']} not done.",
           f"Careful pass: {c['kept']} kept, {c['declined']} declined (the first pass's lyrics stay), {c['failed']} failed, "
           f"{c['no_timed_lyrics']} without timed lyrics, {c['by_a_person']} undone or cancelled by a person, "
           f"{c['not_done']} not done."]
    if r["prep_s"]:
        p = r["prep_s"]
        out.append(f"Preparing a song: median {p['median']:.0f} s, mean {p['mean']:.0f} s, longest {p['max']:.0f} s "
                   f"({p['n']} songs, {p['total'] / 60:.0f} min in all). The run took {r['ran_s'] / 60:.0f} min.")
    if r["failed"]:
        out += ["", "Failed:"] + [f"  {f['artist']} – {f['title']}: {f['error']}"
                                  + (f" (first try: {f['first_error']})" if f.get("first_error") else "")
                                  for f in r["failed"]]
    odd = [x for x in r["rows"] if x["final"] == "ready" and not str(x.get("lyrics") or "").startswith("synced")]
    if odd:
        out += ["", "Ready without timed lyrics:"] + [f"  {x['artist']} – {x['title']}: {x['lyrics']}" for x in odd]
    out += ["", "Each song (waited s, prepared s, length, lyrics, careful pass):"]
    for x in r["rows"]:
        what = x["final"] or "not done"
        t = (f"{x['wait_s']:.0f} / {x['prep_s']:.0f}" if isinstance(x.get("prep_s"), (int, float))
             else "had" if x.get("had") else "-")
        out.append(f"  {what:10} {t:>11}  {mmss(x.get('audio_s')):>5}  {str(x.get('lyrics') or '-'):11} "
                   f"{REFINE_WORDS.get(x.get('careful') or '', x.get('careful') or '-'):22} "
                   f"[{', '.join(x['tags'])}] {x['artist']} – {x['title']}")
    return "\n".join(out) + "\n"


def write_report(r: dict, name: str) -> Path:
    d = report_dir()
    d.mkdir(parents=True, exist_ok=True)
    (d / f"{name}.json").write_text(json.dumps(r, indent=1, ensure_ascii=False))
    txt = d / f"{name}.txt"
    txt.write_text(report_text(r))
    return txt


# ---------------------------------------------------------------- the dry run
def usual_length(artist: str, title: str) -> tuple[float, int, list[float]] | None:
    """The length most of LRCLIB's uploads of the song have: (seconds, how many of them, every length); None when
    it has none. The catalogues' first row is sometimes another edit (a film's 93 s cut of Stayin' Alive)."""
    url = "https://lrclib.net/api/search?" + urllib.parse.urlencode({"artist_name": artist, "track_name": title})
    req = urllib.request.Request(url, headers={"User-Agent": "screen-machine-karaoke/1.0"})
    with urllib.request.urlopen(req, timeout=15) as r:
        rows = json.load(r) or []
    durs = sorted(float(x["duration"]) for x in rows if x.get("duration") and not x.get("instrumental")
                  and title_fits(x.get("trackName") or "", title) and not other_take(x.get("trackName") or "", title))
    if not durs:
        return None
    best = max(durs, key=lambda d: sum(1 for x in durs if abs(x - d) <= 4))
    group = [x for x in durs if abs(x - best) <= 4]
    return statistics.median(group), len(group), durs


def asked_as(w: dict) -> list:
    """What the set says of the song: a resolution is kept for exactly this."""
    return [w["artist"], w["title"], w.get("duration"), w.get("find")]


def dry_run(api: Api, wanted: list[dict], resolved: Kept, lyrics: bool, youtube: bool, gap_s: float,
            fresh: bool = False) -> int:
    """Resolve each song as the page would, and say what its lyrics (and recording) would be; nothing is requested.
    What resolved is kept (import_sets.resolved.json) and the import asks for exactly that; a song resolved before
    (and the same in the set since) isn't searched for again unless ``fresh``. -> how many didn't resolve."""
    src = None
    if lyrics or youtube:
        from routes.karaoke import sources as src      # the worker's own lookups (LRCLIB, YouTube), run here
    lib = api.songs()
    bad, notes = 0, []
    for i, w in enumerate(wanted, 1):
        before = resolved.songs.get(w["key"]) or {}
        if before.get("row") and not fresh and before.get("want", asked_as({**w, "duration": None, "find": None})) == asked_as(w):
            have = next((s for s in lib.values() if s.get("status") != "failed" and same_key(
                song_key(s.get("artist"), s.get("title")), song_key(before["row"].get("artist"), before["row"].get("title")))), None)
            row, how = {**before["row"], "from": "resolved before", "have": have["id"] if have else None}, before.get("found_by")
        else:
            row, how = resolve(api, w)
        if row is None:
            bad += 1
            resolved.songs.pop(w["key"], None)
            print(f"{i:3} NOT FOUND  [{', '.join(w['tags'])}] {w['artist']} – {w['title']}: {how}", flush=True)
            time.sleep(gap_s)
            continue
        have = lib.get(row.get("have") or "")
        line = (f"{i:3} ok  [{', '.join(w['tags'])}] {w['artist']} – {w['title']}  ->  {row.get('artist')} – "
                f"{row.get('title')} ({mmss(row.get('duration'))}, {row.get('from')})"
                + (f" · the library has it ({have['id']})" if have else ""))
        keep = {"row": {k: row.get(k) for k in ("artist", "title", "duration", *FACTS)}, "found_by": how,
                "want": asked_as(w)}
        if lyrics and not have:
            try:
                found = src.lrclib_lyrics(row.get("artist") or "", row.get("title") or "", row.get("duration"))
                keep["lyrics"] = found["kind"] if found else "none"
            except Exception as e:  # noqa: BLE001
                keep["lyrics"] = f"lookup failed: {e}"
            line += f" · lyrics {keep['lyrics']}"
            if keep["lyrics"] != "synced":
                notes.append(f"{w['artist']} – {w['title']}: lyrics {keep['lyrics']}")
            try:                                         # is the row's length the recording people know?
                usual = usual_length(row.get("artist") or "", row.get("title") or "")
            except Exception:  # noqa: BLE001
                usual = None
            d = row.get("duration")
            if usual and d:
                here = sum(1 for x in usual[2] if abs(x - d) <= 4)
                if abs(usual[0] - d) > 10 and usual[1] >= 2 * max(1, here):
                    keep["usual_length"] = usual[0]
                    line += f" · LENGTH: {usual[1]} of LRCLIB's {len(usual[2])} uploads are {usual[0]:.0f} s"
                    notes.append(f"{w['artist']} – {w['title']}: resolved at {d:.0f} s, but {usual[1]} of LRCLIB's "
                                 f"{len(usual[2])} uploads are {usual[0]:.0f} s (the set's \"duration\" picks the recording)")
        if youtube and not have:
            try:
                v = src.best_video(row.get("artist") or "", row.get("title") or "", row.get("duration"))
                keep["video"] = {k: v.get(k) for k in ("video_id", "title", "channel", "duration")}
                line += f" · YouTube “{v.get('title')}” ({v.get('channel')}, {mmss(v.get('duration'))})"
            except Exception as e:  # noqa: BLE001
                keep["video"] = {"error": str(e)}
                line += f" · YOUTUBE: {e}"
                notes.append(f"{w['artist']} – {w['title']}: {e}")
        resolved.songs[w["key"]] = keep
        resolved.save()
        print(line, flush=True)
        if row.get("from") != "resolved before" or youtube:
            time.sleep(gap_s)
    print(f"\n{len(wanted) - bad} of {len(wanted)} resolved" + (f"; {bad} did not" if bad else "") + ".")
    if notes:
        print("To look at:\n  " + "\n  ".join(notes))
    return bad


# ---------------------------------------------------------------- main
def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("sets", nargs="*", help="set names (config/karaoke/sets/<name>.json); none: every set")
    ap.add_argument("--dry-run", action="store_true", help="resolve the songs; request nothing")
    ap.add_argument("--youtube", action="store_true", help="dry run: find each song's recording on YouTube too (slow)")
    ap.add_argument("--no-lyrics", action="store_true", help="dry run: don't look each song's lyrics up on LRCLIB")
    ap.add_argument("--base", default=None, help="the app (default: this machine's, 127.0.0.1)")
    ap.add_argument("--waiting", type=int, default=2, help="how many of its songs may wait to be prepared at once")
    ap.add_argument("--refine-waiting", type=int, default=3, help="how many careful passes may wait at once")
    ap.add_argument("--no-refine", action="store_true", help="no careful pass over the lyrics")
    ap.add_argument("--retry-failed", action="store_true", help="songs that failed in an earlier run: once more")
    ap.add_argument("--fresh", action="store_true", help="search for each song again (not what a dry run resolved)")
    ap.add_argument("--limit", type=int, default=0, help="only the first N songs of the plan")
    ap.add_argument("--only", action="append", default=[], metavar="TEXT",
                    help="only the songs whose artist or title has this text (may be given more than once)")
    ap.add_argument("--until", default=None, metavar="HH:MM", help="ask for nothing new after this time; then report")
    ap.add_argument("--poll", type=float, default=5.0, help="seconds between looks at the library")
    a = ap.parse_args(argv)

    api = Api(a.base or smconfig.url("flask"))
    sets = load_sets(a.sets)
    wanted = plan(sets)
    if a.only:
        wanted = [w for w in wanted if any(norm(t) in norm(f"{w['artist']} {w['title']}") for t in a.only)]
    if a.limit:
        wanted = wanted[:a.limit]
    resolved = Kept(resolved_file())
    print(f"{', '.join(s['id'] + ' (' + str(len(s['songs'])) + ', tag ' + s['tag'] + ')' for s in sets)}: "
          f"{len(wanted)} songs in all.", flush=True)
    if a.dry_run:
        return 1 if dry_run(api, wanted, resolved, not a.no_lyrics, a.youtube, 1.0, a.fresh) else 0

    try:
        if not api.knows_tags():
            print("The running app doesn't have the songs' own tags yet (POST /api/karaoke/songs/<id>/tags): restart "
                  "Flask, then start this again. Nothing was requested.")
            return 2
    except OSError as e:
        print(f"The app doesn't answer at {api.base}: {e}")
        return 2
    until = None
    if a.until:
        h, m = (int(x) for x in a.until.split(":"))
        lt = time.localtime()
        until = time.mktime((lt.tm_year, lt.tm_mon, lt.tm_mday, h, m, 0, 0, 0, -1))
        if until <= time.time():
            until += 86400

    report_dir().mkdir(parents=True, exist_ok=True)
    logf = (report_dir() / "karaoke-import.log").open("a")

    def log(line: str) -> None:
        print(line, flush=True)
        logf.write(line + "\n")
        logf.flush()

    imp = Importer(api, wanted, Kept(state_file()), resolved, waiting=a.waiting, refine=not a.no_refine,
                   refine_waiting=a.refine_waiting, retry_failed=a.retry_failed, fresh=a.fresh, log=log)
    stop: list[str] = []
    for sig in (signal.SIGINT, signal.SIGTERM):
        signal.signal(sig, lambda *_: stop.append("stopped by hand"))
    log(f"{clock(None)} import of {len(wanted)} songs begins ({', '.join(s['id'] for s in sets)}; {a.waiting} waiting at "
        f"a time{'' if a.no_refine else f', the careful pass as each is ready, {a.refine_waiting} waiting'})")
    down = 0.0
    while not stop:
        if until and time.time() >= until and imp.feeding:
            imp.feeding = False                          # what is being prepared finishes; nothing new
            log(f"{clock(None)} it is {a.until}: nothing new is asked for")
        try:
            if imp.step():
                break
            down = 0.0
        except Exception as e:  # noqa: BLE001  the app is restarting (or answered oddly): it carries on when it is back
            if time.time() - down > 60:
                log(f"{clock(None)} the app doesn't answer ({type(e).__name__}: {e}); waiting for it")
                down = time.time()
        if not imp.feeding and until and time.time() >= until + 1800:
            stop.append(f"{a.until} passed and the last songs didn't finish in 30 min")
        time.sleep(a.poll)
    imp.kept.save()
    r = imp.report(stop[0] if stop else (f"at {a.until}" if not imp.feeding else None))
    txt = write_report(r, "karaoke-import-" + time.strftime("%Y%m%d-%H%M"))
    log(f"{clock(None)} done: {r['ready']} ready, {len(r['failed'])} failed, careful pass {r['careful']['kept']} kept / "
        f"{r['careful']['declined']} declined. Report: {txt}")
    return 0


if __name__ == "__main__":
    import smconfig.devices
    smconfig.devices.real("import_set")          # it works through the running app (smconfig/devices.py)
    sys.exit(main())
