"""Timed events from other apps (owner, 30 Nov; docs/API.md "Events"): /api/v1/events is the scheduler's own event
queue, opened to a key with the `events` scope. Nothing new is kept by the scheduler: an event sent here is thrown as
any other (routes/scheduler_utils.throw_event), with its window as the event's own start and expiry, and whichever
schedule has a trigger on its name does what it does with it.

- **Its name is prefixed** `feed.` (PREFIX), so a key can never throw a schedule's own events (`Commission_day` …).
- **It goes to** a screen ticked on the key, or to a group one of those screens is in. Not `global`.
- **The sender's own id** makes it repeatable: the same id with the same body is sent once, however often it is PUT
  (a nightly sync re-sending everything sets nothing off twice); with a changed body the copies no schedule has taken
  yet are withdrawn and it is thrown again. DELETE withdraws the copies not yet taken.
- **A schedule that already took it is told.** What it made (a picture in a bucket, say) is its own to remove, so a
  DELETE inside the window throws `feed_withdrawn` (WITHDRAWN) at each screen whose schedule took the item, with
  {"id": the sender's id, "event": its name}, until the window would have ended. A corrected item is not announced
  that way: it arrives again as itself, and a schedule that keys what it makes on the sender's id replaces it.

This file is the door's own record of what each key sent (accounts.db `api_events`, next to the generations)."""
import hashlib
import json
import re
import time
from pathlib import Path
from datetime import datetime, timedelta

import smconfig
from routes import bucket_select
from routes.api_v1.inputs import Refused
from routes.auth import spaces

PREFIX = "feed."
WITHDRAWN = "feed_withdrawn"     # the door's own event (no dot: neither a sender's name nor a `feed.*` trigger reaches it)
ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]{0,99}$")
NAME_RE = re.compile(r"^[a-z0-9][a-z0-9_.-]{0,59}$")
FIELDS = {"event", "scope", "from", "until", "payload", "display_name", "votes"}
MAX_VOTES = 10000
MAX_PAYLOAD = 16 * 1024
MAX_DAYS = 400               # how far ahead an event may end
_ready = {"db": None}


def _conn():
    db = spaces._conn()
    if _ready["db"] is not db:
        db.execute("CREATE TABLE IF NOT EXISTS api_events ("
                   " key_id TEXT NOT NULL, id TEXT NOT NULL, hash TEXT NOT NULL, event TEXT NOT NULL,"
                   " scope TEXT NOT NULL, active_from TEXT NOT NULL, expires TEXT NOT NULL, payload TEXT,"
                   " display_name TEXT, sent TEXT NOT NULL, created_at REAL NOT NULL, updated_at REAL NOT NULL,"
                   " withdrawn_at REAL, PRIMARY KEY (key_id, id))")
        if "votes" not in [r[1] for r in db.execute("PRAGMA table_info(api_events)")]:
            db.execute("ALTER TABLE api_events ADD COLUMN votes INTEGER")
        _ready["db"] = db
    return db


def _rows(where, args):
    with spaces._lock:
        cur = _conn().execute(f"SELECT * FROM api_events {where}", args)
        names = [c[0] for c in cur.description]
        out = [dict(zip(names, r)) for r in cur.fetchall()]
    for d in out:
        d["payload"] = json.loads(d["payload"]) if d.get("payload") else None
        d["sent"] = json.loads(d["sent"]) if d.get("sent") else {}
    return out


def get(key_id, event_id):
    rows = _rows("WHERE key_id=? AND id=?", (key_id, event_id))
    return rows[0] if rows else None


def listing(key_id):
    return _rows("WHERE key_id=? ORDER BY active_from, id", (key_id,))


# ---------------------------------------------------------------- who may send where

def _with_bucket():
    return [d for d in smconfig.destinations() if d.get("has_bucket")]


def scopes_for(key, local=False):
    """Where this key may send: its ticked screens and every group one of them is in (a process on this machine:
    every screen and group)."""
    mine = [d for d in _with_bucket() if local or d["id"] in (key.get("destinations") or [])]
    groups = sorted({g for d in mine for g in d.get("groups") or [] if isinstance(g, str) and g != "global"})
    return {"screens": [d["id"] for d in mine], "groups": groups}


# ---------------------------------------------------------------- the request

def _when(value, name, end=False):
    dt = bucket_select.parse_when(value, end=end)
    if dt is bucket_select._BAD:
        raise Refused("bad_request", f"{name} is a date (2026-12-03) or a date and time (2026-12-03T14:30, in the "
                                     f"house's own time unless it carries an offset)")
    return dt


def check(body, key, local=False, now=None):
    """The request, checked: {event, scope, active_from, expires, payload, display_name}. Raises Refused."""
    now = now or datetime.now()
    if not isinstance(body, dict):
        raise Refused("bad_request", "send a JSON object")
    unknown = sorted(set(body) - FIELDS)
    if unknown:
        raise Refused("bad_request", f"unknown field(s): {', '.join(unknown)}")
    name = body.get("event")
    if isinstance(name, str) and name.startswith(PREFIX):
        name = name[len(PREFIX):]
    if not isinstance(name, str) or not NAME_RE.match(name):
        raise Refused("bad_request", "event is a name of lower-case letters, digits, . _ - (up to 60); it is thrown "
                                     f"as {PREFIX}<name>")
    scope = body.get("scope")
    allowed = scopes_for(key, local)
    if not isinstance(scope, str) or not scope:
        raise Refused("bad_request", "scope is a screen or a group: see GET /api/v1/events")
    if scope not in allowed["screens"] and scope not in allowed["groups"]:
        raise Refused("scope_not_allowed", f"this key may not send to {scope}: see GET /api/v1/events")
    start = _when(body.get("from"), "from") or now
    end = _when(body.get("until"), "until", end=True)
    if end is None:
        raise Refused("bad_request", "until is needed: when the event lapses")
    if end <= start:
        raise Refused("bad_request", "until is after from")
    if end <= now:
        raise Refused("bad_request", "until is already past")
    if end > now + timedelta(days=MAX_DAYS):
        raise Refused("bad_request", f"until is at most {MAX_DAYS} days ahead")
    payload = body.get("payload")
    if payload is None:
        payload = {}
    if not isinstance(payload, dict) or len(json.dumps(payload)) > MAX_PAYLOAD:
        raise Refused("bad_request", f"payload is a JSON object of up to {MAX_PAYLOAD // 1024} KB")
    display = body.get("display_name")
    if display is not None and (not isinstance(display, str) or len(display) > 120):
        raise Refused("bad_request", "display_name is text of up to 120 characters")
    # votes (owner, 3 Dec): the people who liked the post (Slack thumbs); more airtime for its card. Not part of what
    # the item is, so a change never draws the card again (_hash leaves it out); absent = as it was
    votes = body.get("votes")
    if votes is not None and (isinstance(votes, bool) or not isinstance(votes, int) or not 0 <= votes <= MAX_VOTES):
        raise Refused("bad_request", f"votes is a whole number from 0 to {MAX_VOTES}")
    # a draft (payload.draft: a picture to make now and show later, when it is approved) is delivered at once, however
    # far ahead its `from` is: the schedule makes its card without showing it (owner, 1 Dec; notion-bot 056)
    if payload.get("draft") is True and start > now:
        start = now
    return {"event": PREFIX + name, "scope": scope, "from": body.get("from"),
            "active_from": start.replace(microsecond=0), "expires": end.replace(microsecond=0),
            "payload": payload, "display_name": display, "votes": votes}


def _hash(asked):
    """What makes two sends the same: `from` as it was written (an absent one means "now", whenever it is sent)."""
    same = {"event": asked["event"], "scope": asked["scope"], "from": asked["from"],
            "expires": asked["expires"].isoformat(), "payload": asked["payload"], "display_name": asked["display_name"]}
    return hashlib.sha256(json.dumps(same, sort_keys=True, default=str).encode()).hexdigest()


# ---------------------------------------------------------------- the scheduler's queue

def _pending(sent):
    """The screens whose copy no schedule has taken yet (still in the scheduler's queue)."""
    import routes.scheduler_utils as su
    out = []
    with su._state_lock:
        for dest, uid in (sent or {}).items():
            queues = su.active_events.get(dest) or {}
            if any(e.unique_id == uid for q in queues.values() for e in list(q)):
                out.append(dest)
    return out


def _withdraw_copies(sent):
    import routes.scheduler_utils as su
    taken_back = []
    with su._state_lock:
        for dest in _pending(sent):
            su.clear_events_for_destination(dest, None, sent[dest], True)
            taken_back.append(dest)
    _save(taken_back)
    return taken_back


def _save(dests):
    """Write the queues of screens whose scheduler state is in memory, so a restart keeps what was sent. A screen
    never loaded is left alone (saving it would write an empty schedule over its file)."""
    import routes.scheduler_utils as su
    for dest in dests:
        if dest in su.scheduler_states:
            try:
                su.update_scheduler_state(dest, force_save=True)
            except Exception:
                pass


def _throw(asked):
    import routes.scheduler_utils as su
    start = asked["active_from"]
    ttl = max(1, int((asked["expires"] - start).total_seconds()))      # the event's expiry is its start + ttl
    result = su.throw_event(scope=asked["scope"], key=asked["event"], ttl=ttl, future_time=start.isoformat(),
                            display_name=asked["display_name"], payload=asked["payload"])
    sent = dict(zip(result.get("destinations") or [], result.get("unique_ids") or []))
    _save(list(sent))
    return sent


# ---------------------------------------------------------------- put, withdraw, show

def put(key_id, event_id, asked):
    """Send it, or send it again if it changed. -> (row, "created" | "replaced" | "unchanged")."""
    h = _hash(asked)
    old = get(key_id, event_id)
    if old and old["hash"] == h and not old["withdrawn_at"]:
        _set_votes(key_id, event_id, asked.get("votes"), old)
        return get(key_id, event_id), "unchanged"
    if old and not old["withdrawn_at"]:
        _withdraw_copies(old["sent"])
    sent = _throw(asked)
    now = time.time()
    with spaces._lock:
        db = _conn()
        db.execute("INSERT OR REPLACE INTO api_events (key_id, id, hash, event, scope, active_from, expires, payload,"
                   " display_name, sent, created_at, updated_at, withdrawn_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,NULL)",
                   (key_id, event_id, h, asked["event"], asked["scope"], asked["active_from"].isoformat(),
                    asked["expires"].isoformat(), json.dumps(asked["payload"]), asked["display_name"],
                    json.dumps(sent), old["created_at"] if old else now, now))
        db.commit()
    _set_votes(key_id, event_id, asked.get("votes"), old)
    return get(key_id, event_id), ("replaced" if old else "created")


def _set_votes(key_id, event_id, votes, old):
    """Keep an item's votes (None: as they were) and give them to the screens' fair shares, under its id tag, which
    every version of its card carries (routes/bucket_select.py "fair shares")."""
    if votes is None:
        votes = (old or {}).get("votes")
        if votes is None:
            return
    with spaces._lock:
        db = _conn()
        db.execute("UPDATE api_events SET votes=? WHERE key_id=? AND id=?", (int(votes), key_id, event_id))
        db.commit()
    row = get(key_id, event_id) or {}
    tag = (row.get("payload") or {}).get("id") if isinstance(row.get("payload"), dict) else None
    bucket_select.set_votes(str(tag or event_id), int(votes))   # the schedule tags a card with payload.id


def _tell_takers(row, event_id, back):
    """Throw WITHDRAWN at each screen whose schedule took the item (it is no longer queued there and its window is
    still open), so that schedule can remove what it made. -> the screens told."""
    import routes.scheduler_utils as su
    now = datetime.now()
    end = datetime.fromisoformat(row["expires"])
    if end <= now or datetime.fromisoformat(row["active_from"]) > now:
        return []
    told = [dest for dest in row["sent"] if dest not in back]
    for dest in told:
        su.throw_event(scope=dest, key=WITHDRAWN, ttl=max(60, int((end - now).total_seconds())),
                       display_name=f"Withdrawn: {row['display_name'] or event_id}",
                       payload={"id": event_id, "event": row["event"]})
    _save(told)
    return told


def withdraw(key_id, event_id):
    """Take back the copies no schedule has taken, and tell the schedules that took one. -> the row, or None when
    this key sent no such event."""
    old = get(key_id, event_id)
    if not old:
        return None
    if not old["withdrawn_at"]:
        _tell_takers(old, event_id, _withdraw_copies(old["sent"]))
        with spaces._lock:
            db = _conn()
            db.execute("UPDATE api_events SET withdrawn_at=?, updated_at=? WHERE key_id=? AND id=?",
                       (time.time(), time.time(), key_id, event_id))
            db.commit()
    return get(key_id, event_id)


def _card_item(row):
    """An item a `feed.*` schedule draws a card for (the contract's six kinds carry `kind` and `text`), not a screen
    event (next / previous / hold / release)."""
    p = row.get("payload") or {}
    return isinstance(p, dict) and bool(p.get("kind")) and bool(p.get("text"))


REDELIVER_WITHIN_S = 30 * 60    # how recent a send must be for a restart to send it again


def redeliver_unmade(now=None):
    """Send again, to each screen whose schedule took it, an item sent in the last half hour whose current version has
    no card there: a draft (made now, shown on approval), or an item inside its window. Run once at start-up: a
    restart kills the drawing in hand and empties the schedulers' instruction queues, so an item taken just before it
    would never get its card (2 Dec, 08:11: the bowling draft was taken, its drawing started, and a Flask restart 5 s
    later lost it; notion-bot 059). Older items are left alone (two from 1 Dec were taken before the-beast drew cards).
    Items still in a scheduler's event queue are left there; they are taken again as they are. -> [(id, screen)]"""
    import routes.scheduler_utils as su
    now = now or datetime.now()
    done = []
    for row in _rows("WHERE withdrawn_at IS NULL AND updated_at >= ?", (now.timestamp() - REDELIVER_WITHIN_S,)):
        try:
            end, start = datetime.fromisoformat(row["expires"]), datetime.fromisoformat(row["active_from"])
            draft = (row["payload"] or {}).get("draft") is True
            if end <= now or not _card_item(row) or not (draft or start <= now):
                continue
            version = int((row["payload"] or {}).get("version") or 1)
            pending = set(_pending(row["sent"]))
            made = {c["screen"] for c in cards(row) if c["version"] == version}
            sent = dict(row["sent"])
            for dest in [d for d in row["sent"] if d not in pending and d not in made]:
                result = su.throw_event(scope=dest, key=row["event"], ttl=max(1, int((end - start).total_seconds())),
                                        future_time=start.isoformat(), display_name=row["display_name"],
                                        payload=row["payload"])
                sent.update(zip(result.get("destinations") or [], result.get("unique_ids") or []))
                done.append((row["id"], dest))
            if sent != row["sent"]:
                _save([d for d in sent if sent[d] != row["sent"].get(d)])
                with spaces._lock:
                    db = _conn()
                    db.execute("UPDATE api_events SET sent=? WHERE key_id=? AND id=?",
                               (json.dumps(sent), row["key_id"], row["id"]))
                    db.commit()
        except Exception as e:
            from utils.logger import error
            error(f"[api] events: could not send {row.get('id')} again: {e}")
    if done:
        from utils.logger import info
        info(f"[api] events: sent again after a restart (taken, no card drawn yet): {done}")
    return done


def cards(row):
    """The picture each screen made for this item, current version first: [{screen, version, url, made_at, showing}]
    (owner, 1 Dec: the bot posts the card back in the post's Slack thread). Found by the item's id tag, which the
    schedule gives what it makes (and "<id>-v<n>" for the version). A card drawn through a generate `check` also
    carries its result (notion-bot 060): checked ("ok" / "not checked" / "fallback"), retried, and fallback."""
    import re
    from routes.bucketer import ALLOWED_EXT, bucket_path
    from routes.utils import sidecar_path
    want = bucket_select.normalise_tag(str(row["id"]))
    out = []
    for dest in row["sent"] or []:
        try:
            folder = bucket_path(dest)
            files = [f for f in folder.iterdir() if f.is_file() and f.suffix.lower() in ALLOWED_EXT]
        except OSError:
            continue
        for f in files:
            try:
                side = json.loads(sidecar_path(f).read_text("utf-8"))
            except Exception:
                side = {}
            side = side if isinstance(side, dict) else {}
            tags = side.get("tags") if isinstance(side.get("tags"), list) else []
            if want not in tags:
                continue
            v = max([int(m.group(1)) for t in tags for m in [re.fullmatch(re.escape(want) + r"-v(\d+)", str(t))] if m]
                    or [1])
            start, end = bucket_select.window(f)
            video = f.suffix.lower() in (".mp4", ".mov")
            out.append({"screen": dest, "version": v, "file": f.name, "media": "video" if video else "image",
                        # a video's preview still, its caption included (notion-bot 070): made on first request
                        **({"poster": f"/api/v1/events/{row['id']}/cards/{dest}/{f.name}/poster"} if video else {}),
                        "url": f"/api/v1/events/{row['id']}/cards/{dest}/{f.name}",
                        "made_at": datetime.fromtimestamp(f.stat().st_mtime).isoformat(timespec="seconds"),
                        "showing": bucket_select.in_window(start, end, datetime.now()),
                        **{k: side[k] for k in ("checked", "retried", "fallback") if side.get(k) is not None}})
    return sorted(out, key=lambda c: (c["screen"], -c["version"], c["made_at"]), reverse=False)


def poster(video):
    """A JPEG of one frame of a video card, a few seconds in (its caption is on every frame), made once and kept by the
    video's name and time in output/_posters. -> its path."""
    import subprocess
    from routes.bucketer import BASE_OUTPUT
    st = video.stat()
    out = Path(BASE_OUTPUT) / "_posters" / f"{video.name}.{st.st_mtime_ns}.jpg"
    if not out.exists():
        out.parent.mkdir(parents=True, exist_ok=True)
        try:
            secs = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0",
                                         str(video)], capture_output=True, text=True, timeout=30).stdout.strip() or 0)
        except ValueError:
            secs = 0.0
        tmp = out.with_name(f".{out.name}.tmp.jpg")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{min(3.0, secs / 3):.2f}", "-i", str(video),
                        "-frames:v", "1", "-q:v", "3", str(tmp)], check=True, capture_output=True, timeout=60)
        tmp.replace(out)
    return out


def view(row, now=None, with_cards=False):
    now = now or datetime.now()
    start, end = datetime.fromisoformat(row["active_from"]), datetime.fromisoformat(row["expires"])
    waiting = _pending(row["sent"]) if not row["withdrawn_at"] and end > now else []
    state = ("withdrawn" if row["withdrawn_at"] else "over" if end <= now else "waiting" if start > now else "open")
    return {"id": row["id"], "object": "event", "event": row["event"], "scope": row["scope"],
            "from": row["active_from"], "until": row["expires"], "payload": row["payload"],
            "display_name": row["display_name"], "state": state, "votes": row.get("votes") or 0,
            # each screen the scope reached: true once a schedule there took it (or it lapsed untaken)
            "taken": {dest: dest not in waiting for dest in row["sent"]},
            # one item's GET only: each reads its screens' folders (1 Dec: in the listing it timed out the bot)
            **({"cards": cards(row)} if with_cards else {}),
            "created_at": row["created_at"], "updated_at": row["updated_at"]}
