"""Record session (owner, 2 Dec: "we're likely to want to record the pianist's entire set on midi for future ref ...
recording works well for the entire evening not just for a single track"; "record session should be both mp4 of live
audio AND midi").

The recording is made where the sound and the MIDI are captured: the drawing-room sender (tools/show_sender, its
Tape) writes the mic and the piano's MIDI to its own disk, so neither the house network (the room mic's UDP dropped
30-70 % under load on 29 Nov) nor a restart here loses any of it. This part only says when:

* **Start** (POST /api/v1/session {"on": true}): a new id (local time, ``YYYYMMDD-HHMMSS``), saved in
  ``STATE_DIR/session.json``; every SUBSCRIBE then carries ``record: {"id"}`` (receiver.set_record), and the mic is
  wanted for it (mic.add_want "session": the Mic switch's Mute still wins, and then only the MIDI is recorded). After a
  restart here the saved id goes out again: the same recording carries on.
* **Stop** ({"on": false}): ``record: null`` for STOP_SAY_S (every sender hears it), then nothing; and
  tools/session_tape/fetch.py runs (nice 19, its own process): it pulls the folder over ssh and makes the .m4a (AAC
  in MP4) and the .mid on one timeline, and adds the .mid to the piano recordings ("Session <date>").
* **The view** (GET /api/v1/session): {recording, id, started_at, elapsed_s, box: the sender's own word from its mic
  heartbeat ({id, s, notes, audio_s, rec_audio, err, age_s}) or null, fetch: {state: idle|running|done|failed, ...},
  sessions: the fetched ones, newest first, each with its files}. GET /api/v1/session/files/<id>/<name> serves a
  fetched .m4a or .mid. The sender stops by itself after 30 min with no SUBSCRIBE at all (a forgotten session).

* **The journal** (tools/session_tape/journal.py, owner 3 Dec: "the full session transcript INCLUDING metadata markers
  from the running app"): its own process while recording, started again if it dies, ended by Stop; it writes
  <sessions>/<id>/journal/ and config/. POST /api/v1/session/mark {"note"} adds a marked moment. While recording, the
  box's finished audio files are moved here every SYNC_S (fetch.py --sync: the box is a buffer). The layout and what
  each stream is for: docs/SESSION_RECORDING.md.

Nothing here raises into the service; a bad state file starts not recording and says so.
"""

from __future__ import annotations

import json
import logging
import os
import pathlib
import subprocess
import sys
import threading
import time
from typing import Any, Callable, Optional

from aiohttp import web

from . import contract

log = logging.getLogger("show_service.session_tape")

STATE_FILE = contract.STATE_DIR / "session.json"
SESSIONS_DIR = pathlib.Path.home() / ".local" / "share" / "screen-machine" / "sessions"
FETCH = contract.REPO_ROOT / "tools" / "session_tape" / "fetch.py"
JOURNAL = contract.REPO_ROOT / "tools" / "session_tape" / "journal.py"
JOURNAL_RETRY_S = 20.0                    # a journal that died is started again after this (same session, next file)
STOP_SAY_S = 60.0                         # record: null this long after Stop, so every sender hears it
FETCH_AFTER_S = 5.0                       # the sender closes its files on hearing null: a moment before pulling
TICK_S = 1.0
SYNC_S = 180.0                            # while recording: move the box's finished audio here this often (the box
                                          # is a buffer, owner 3 Dec); a 10-min file waits there at most ~13 min
FILE_TYPES = {".m4a": "audio/mp4", ".mid": "audio/midi", ".flac": "audio/flac"}


class SessionTape:
    def __init__(self, rx: Any, *, state_file: pathlib.Path = STATE_FILE, out_dir: pathlib.Path = SESSIONS_DIR,
                 recordings_fn: Optional[Callable[[], Optional[pathlib.Path]]] = None,
                 python: str = sys.executable, wall: Callable[[], float] = time.time) -> None:
        self.rx = rx
        self.state_file, self.out_dir = pathlib.Path(state_file), pathlib.Path(out_dir)
        self.recordings_fn, self.python, self.wall = recordings_fn, python, wall
        self.lock = threading.Lock()
        self.id: Optional[str] = None
        self.started: Optional[float] = None
        self.error: Optional[str] = None
        self.stop_until = 0.0                 # wall: say null until then
        self.fetch: dict = {"state": "idle"}
        self._fetch_due: Optional[tuple[str, float]] = None
        self._sync_at = 0.0                   # wall: the next move of the box's finished files
        self._jproc: Optional[subprocess.Popen] = None   # the journal we started (reaped here); after a restart of
        self._j_try = 0.0                     # this service it runs on by itself: found by its pid file
        self._j_stop: Optional[str] = None    # a session whose journal is to be ended
        self.synced: dict = {}                # the last one: {at, moved, box_left, error?}
        self._wake = threading.Event()
        self._thread: Optional[threading.Thread] = None
        self.on_change: Optional[Callable[[], None]] = None   # the mic's wake (its want reads active())
        self._load()
        self._tell()

    def attach(self, rx: Any) -> None:
        """The receiver, once it exists (it is made after the bus's routes)."""
        self.rx = rx
        with self.lock:
            self._tell()

    # -- state ---------------------------------------------------------------------------------------------------------
    def active(self) -> bool:
        return self.id is not None

    def _load(self) -> None:
        try:
            if self.state_file.exists():
                o = json.loads(self.state_file.read_text())
                rid = o.get("id")
                if isinstance(rid, str) and rid:
                    self.id, self.started = rid, float(o.get("started") or self.wall())
                    log.info("session %s: still recording (resumed after a restart)", rid)
        except (OSError, ValueError, TypeError) as e:
            self.error = f"{self.state_file.name} unreadable ({type(e).__name__}): not recording"

    def _save(self) -> None:
        try:
            self.state_file.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.state_file.with_suffix(".tmp")
            tmp.write_text(json.dumps({"v": 1, "id": self.id, "started": self.started}))
            os.replace(tmp, self.state_file)
        except OSError as e:
            self.error = f"couldn't save {self.state_file.name}: {e}"

    def _tell(self) -> None:
        if self.rx is None or not hasattr(self.rx, "set_record"):
            return
        from . import vban
        if self.id is not None:
            self.rx.set_record(self.id)
        elif self.wall() < self.stop_until:
            self.rx.set_record(None)
        else:
            self.rx.set_record(vban._NO_RECORD)

    # -- control -------------------------------------------------------------------------------------------------------
    def set_on(self, on: bool) -> dict:
        with self.lock:
            if on and self.id is None:
                self.id = time.strftime("%Y%m%d-%H%M%S", time.localtime(self.wall()))
                self.started = self.wall()
                self.stop_until = 0.0
                self._sync_at, self.synced = self.wall() + SYNC_S, {}
                log.info("session %s: recording", self.id)
            elif not on and self.id is not None:
                log.info("session %s: stopped after %.0f s", self.id, self.wall() - (self.started or self.wall()))
                self._fetch_due = (self.id, self.wall() + FETCH_AFTER_S)
                self.fetch = {"state": "waiting", "id": self.id}
                self._j_stop = self.id
                self.id, self.started = None, None
                self.stop_until = self.wall() + STOP_SAY_S
            self._save()
            self._tell()
        self._wake.set()
        if self.on_change is not None:
            try:
                self.on_change()
            except Exception:
                log.exception("session tape: on_change failed")
        return self.view()

    def fetch_again(self, rid: str) -> dict:
        if not _safe(rid):
            raise ValueError("bad id")
        with self.lock:
            self._fetch_due = (rid, self.wall())
            self.fetch = {"state": "waiting", "id": rid}
        self._wake.set()
        return self.view()

    # -- thread --------------------------------------------------------------------------------------------------------
    def start(self) -> None:
        self._thread = threading.Thread(target=self._run, name="show-session", daemon=True)
        self._thread.start()

    def _run(self) -> None:
        while True:
            self._wake.wait(TICK_S)
            self._wake.clear()
            try:
                with self.lock:
                    self._tell()
                    due = self._fetch_due
                    if due is not None and self.wall() >= due[1]:
                        self._fetch_due = None
                        self.fetch = {"state": "running", "id": due[0], "since": self.wall()}
                    else:
                        due = None
                    sync = self.id if (self.id is not None and due is None and self.wall() >= self._sync_at) else None
                    if sync is not None:
                        self._sync_at = self.wall() + SYNC_S
                    jstop, self._j_stop = self._j_stop, None
                    rid = self.id
                if jstop is not None:
                    self._journal_end(jstop)
                if rid is not None:
                    self._journal_keep(rid)
                if due is not None:
                    self._do_fetch(due[0])
                elif sync is not None:
                    self._do_sync(sync)
            except Exception:
                log.exception("session tape tick failed")

    # -- the journal (tools/session_tape/journal.py: the app's own streams, owner 3 Dec) ---------------------------------
    def _journal_pid(self, rid: str) -> Optional[int]:
        """The running journal of this session (its pid file, checked against the process), else None."""
        try:
            pid = int((self.out_dir / rid / "journal" / "journal.pid").read_text().strip())
            cmd = pathlib.Path(f"/proc/{pid}/cmdline").read_bytes().split(b"\0")
        except (OSError, ValueError):
            return None
        return pid if any(b"journal.py" in c for c in cmd) and rid.encode() in cmd else None

    def _journal_keep(self, rid: str) -> None:
        if self._jproc is not None and self._jproc.poll() is not None:
            log.warning("session %s: the journal ended (%s)", rid, self._jproc.returncode)
            self._jproc = None
        if self._journal_pid(rid) is not None or self.wall() < self._j_try:
            return
        self._j_try = self.wall() + JOURNAL_RETRY_S
        d = self.out_dir / rid / "journal"
        try:
            d.mkdir(parents=True, exist_ok=True)
            with (d / "journal.log").open("ab") as err:
                self._jproc = subprocess.Popen(["nice", "-n", "5", self.python, str(JOURNAL), "--id", rid, "--dir",
                                                str(self.out_dir / rid)], stdin=subprocess.DEVNULL,
                                               stdout=subprocess.DEVNULL, stderr=err, start_new_session=True)
            log.info("session %s: journal started (pid %d)", rid, self._jproc.pid)
        except OSError as e:
            log.warning("session %s: can't start the journal: %s", rid, e)

    def _journal_end(self, rid: str) -> None:
        pid = self._journal_pid(rid)
        if pid is not None:
            try:
                os.kill(pid, 15)                  # it closes, gzips and writes its manifest
            except OSError:
                pass
        if self._jproc is not None:
            try:
                self._jproc.wait(timeout=30)
            except subprocess.TimeoutExpired:
                log.warning("session %s: the journal is slow to end", rid)
            self._jproc = None

    def journal_view(self, rid: Optional[str]) -> Optional[dict]:
        if rid is None:
            return None
        m = {}
        try:
            m = json.loads((self.out_dir / rid / "journal" / "manifest.json").read_text())
        except (OSError, ValueError):
            pass
        st = m.get("streams") or {}
        return {"running": self._journal_pid(rid) is not None, "streams": len(st), "runs": m.get("runs"),
                "lines": sum(v.get("lines", 0) for v in st.values()),
                "mb": round(sum(v.get("disk_bytes", v.get("bytes", 0)) for v in st.values()) / 1e6, 1)}

    def mark(self, note: str, source: str) -> dict:
        """A moment someone marked (\"that was great\", \"lights wrong here\"): into the journal's marks stream."""
        rid = self.id
        if rid is None:
            raise ValueError("not recording")
        d = self.out_dir / rid / "journal"
        d.mkdir(parents=True, exist_ok=True)
        row = {"t": round(self.wall(), 3), "note": note[:500], "source": source[:64]}
        with (d / "marks.jsonl").open("a") as f:
            f.write(json.dumps(row) + "\n")
        return row

    def _do_sync(self, rid: str) -> None:
        """fetch.py --sync: the box's finished audio files moved here, its MIDI copied (nothing made)."""
        cmd = ["nice", "-n", "19", self.python, str(FETCH), "--id", rid, "--out", str(self.out_dir), "--sync"]
        try:
            p = subprocess.run(cmd, capture_output=True, text=True, timeout=1800)
            if p.returncode == 0:
                res = {"at": round(self.wall()), **(json.loads(p.stdout.strip().splitlines()[-1]).get("synced") or {})}
            else:
                res = {"at": round(self.wall()), "error": (p.stderr or p.stdout).strip()[-300:]}
        except Exception as e:
            res = {"at": round(self.wall()), "error": f"{type(e).__name__}: {e}"}
        if res.get("error"):
            log.warning("session %s: sync from the box failed: %s", rid, res["error"])
        with self.lock:
            self.synced = res

    def _do_fetch(self, rid: str) -> None:
        cmd = ["nice", "-n", "19", self.python, str(FETCH), "--id", rid, "--out", str(self.out_dir)]
        folder = self.recordings_fn() if self.recordings_fn else None
        if folder is not None:
            cmd += ["--recordings", str(folder)]
        try:
            p = subprocess.run(cmd, capture_output=True, text=True, timeout=7200)
            if p.returncode == 0:
                out = json.loads(p.stdout.strip().splitlines()[-1])
                res = {"state": "done", "id": rid, **{k: out.get(k) for k in (
                    "audio", "audio_s", "silence_s", "midi", "notes", "midi_s", "recording", "why")}}
            else:
                res = {"state": "failed", "id": rid, "error": (p.stderr or p.stdout).strip()[-400:]}
        except Exception as e:
            res = {"state": "failed", "id": rid, "error": f"{type(e).__name__}: {e}"}
        log.info("session %s: fetch %s", rid, res)
        with self.lock:
            self.fetch = res

    # -- view ----------------------------------------------------------------------------------------------------------
    def _sessions(self) -> list[dict]:
        out = []
        try:
            dirs = sorted((d for d in self.out_dir.iterdir() if d.is_dir() and _safe(d.name)), reverse=True)
        except OSError:
            return out
        for d in dirs[:20]:
            try:
                made = json.loads((d / "session.json").read_text()).get("made") or {}
            except (OSError, ValueError):
                made = {}
            files = [f.name for f in sorted(d.iterdir()) if f.suffix in FILE_TYPES]
            out.append({"id": d.name, "title": made.get("title") or d.name, "files": files,
                        "audio_s": made.get("audio_s"), "notes": made.get("notes")})
        return out

    def view(self) -> dict:
        box = None
        if self.rx is not None and hasattr(self.rx, "tapes"):
            for t in self.rx.tapes().values():
                if t.get("age_s", 1e9) <= 10 and (box is None or t.get("id") == self.id):
                    box = t
        now = self.wall()
        return {"recording": self.id is not None, "id": self.id,
                "started_at": None if self.started is None else round(self.started, 3),
                "elapsed_s": None if self.started is None else round(now - self.started),
                "box": box, "synced": dict(self.synced), "journal": self.journal_view(self.id),
                "fetch": dict(self.fetch), "sessions": self._sessions(),
                "error": self.error}

    # -- routes ----------------------------------------------------------------------------------------------------------
    def routes(self, app: web.Application) -> None:
        app.router.add_get("/api/v1/session", self._get)
        app.router.add_post("/api/v1/session", self._post)
        app.router.add_post("/api/v1/session/fetch/{id}", self._refetch)
        app.router.add_post("/api/v1/session/mark", self._mark)
        app.router.add_get("/api/v1/session/files/{id}/{name}", self._file)

    async def _get(self, request: web.Request) -> web.Response:
        return web.json_response(self.view())

    async def _post(self, request: web.Request) -> web.Response:
        try:
            body = await request.json()
        except Exception:
            body = None
        on = body.get("on") if isinstance(body, dict) else None
        if not isinstance(on, bool):
            return web.json_response({"error": "bad_request", "detail": 'send {"on": true|false}'}, status=400)
        return web.json_response(self.set_on(on))

    async def _mark(self, request: web.Request) -> web.Response:
        try:
            body = await request.json()
        except Exception:
            body = None
        note = body.get("note") if isinstance(body, dict) else None
        if not isinstance(note, str) or not note.strip():
            return web.json_response({"error": "bad_request", "detail": 'send {"note": "..."}'}, status=400)
        try:
            return web.json_response(self.mark(note.strip(), str(body.get("source") or "api")))
        except ValueError:
            return web.json_response({"error": "not_recording"}, status=409)

    async def _refetch(self, request: web.Request) -> web.Response:
        try:
            return web.json_response(self.fetch_again(request.match_info["id"]))
        except ValueError:
            return web.json_response({"error": "bad_id"}, status=400)

    async def _file(self, request: web.Request) -> web.Response:
        rid, name = request.match_info["id"], request.match_info["name"]
        path = self.out_dir / rid / name
        if not _safe(rid) or "/" in name or path.suffix not in FILE_TYPES or not path.is_file():
            return web.json_response({"error": "not_found"}, status=404)
        return web.FileResponse(path, headers={"Content-Type": FILE_TYPES[path.suffix],
                                               "Content-Disposition": f'attachment; filename="{name}"'})


def _safe(rid: Any) -> bool:
    return isinstance(rid, str) and 1 <= len(rid) <= 64 and all(c.isalnum() or c in "-_" for c in rid)
