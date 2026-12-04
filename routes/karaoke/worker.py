"""karaoke.worker: makes requested songs singable, two lanes at once (docs/KARAOKE.md "Preparing a song").

The CPU lane (find, download, lyrics)          the GPU lane (one GPU job at a time: VRAM is tight with both TVs live)
  fetching   resolve the request to a           separating  tools/karaoke/separate.py in the karaoke venv:
             recording and download its audio,              instrumental.wav + vocals.wav; then both to AAC for
             every LRCLIB upload of the song                the browser (beside the hearing, on threads of their own)
             looked up beside the download;     lyrics      Whisper hears the vocal (tools/karaoke/transcribe.py), the
             then the audio to WAV                          upload whose words fit the singing is kept, each line
                                                            timed to where it is sung, and each word timed
                                                            (tools/karaoke/align.py). No upload fits: the lines are
                                                            what was heard.
ready        the song can be played (lyrics.json written, the WAVs gone, once the encodes are done too)

While one song is on the GPU, the next one's download and lookups run, so it reaches the GPU the moment the first
leaves it. The GPU takes the song whose turn is soonest (a song queued to sing before a Library-only one; in the
queue, the earlier one; Play now on one being prepared puts it at the top). A Library-only song on the GPU gives way
to a song queued to sing that is waiting for it (its tool stopped, it waits again, its stage starts over); a song
queued to sing is never cut short.
The careful pass (refine) runs on the GPU lane when no song waits to be prepared, or, where the deployment gives it a
GPU of its own (host.karaoke_careful_gpu; PC22: the Quadro P4000, which renders the north TV only while a screen is
live), in a third lane, karaoke-careful-<gpu>, on that GPU whenever no stream session renders there, whatever the
first pass is doing; a session starting on that GPU stops it (it waits, and starts again from the beginning). The
deployment may give it several GPUs (a list: a lane on each, a song each); on the first pass's own GPU
(host.karaoke_gpu, else 0) the lane also waits for, and gives way to, a song being prepared. Each lane takes
pace.CAREFUL_LANE_SHARE of its GPU (owner, 3 Dec: "throttle it to 70% of gpu and spread it over the two gpus").
How much of the GPU it may take while something plays live: karaoke/pace.py. A failure marks the song failed with a
reason a person can read; Retry queues it again. One line a song at ready ("prep timing") gives each stage's seconds.
"""
from __future__ import annotations

import json
import shutil
import os
import signal
import subprocess
import tempfile
import threading
import time
import traceback
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

import smconfig
from utils.logger import error, info

from . import duet as duet_mod
from . import lyrics as lyr
from . import pace
from . import sources as src
from .sources import SourceError
from .store import WORKING, Store, song_dir, song_key

SEPARATE = smconfig.REPO_ROOT / "tools" / "karaoke" / "separate.py"
BEATS = smconfig.REPO_ROOT / "tools" / "karaoke" / "beats.py"
ALIGN = smconfig.REPO_ROOT / "tools" / "karaoke" / "align.py"
TRANSCRIBE = smconfig.REPO_ROOT / "tools" / "karaoke" / "transcribe.py"
REFINE = smconfig.REPO_ROOT / "tools" / "karaoke" / "refine.py"
VOICES = smconfig.REPO_ROOT / "tools" / "karaoke" / "voices.py"
MIN_HEARD_WORDS = 12      # fewer heard than this: nothing to time lyrics by (an instrumental, or a failed hearing)
MIN_HEARD_PER_MIN = 20    # and at least this many a minute of song: a real vocal, not a few stray words
# Whisper's stock lines on silence or music without words ("Thank you." every 30 s: 26 Nov, The Sound of Silence's
# empty lead stem): never lyrics.
STOCK_HEARD = ("thank you", "thanks for watching", "thank you for watching", "subscribe", "you", "bye",
               "subtitles by", "amara org", "music")
# The lead vocal stem this much (dB) quieter than the backing, or quieter than QUIET_VOCAL_DB: the karaoke model kept
# the singing as "backing" (two equal voices: 26 Nov, Simon & Garfunkel). Then the singing is all taken out instead.
QUIET_VOCAL_GAP_DB = 35.0
QUIET_VOCAL_DB = -60.0
ALL_VOCALS_MODEL = "model_bs_roformer_ep_317_sdr_12.9755.ckpt"   # BS-Roformer Viperx 1297: every voice out
CAREFUL_POLL_S = 10.0     # the careful lane looks this often whether its GPU is free again
# A song with timed lyrics is referred for the careful pass as soon as it is ready (owner, 3 Dec: "in future this
# won't occur with such frequency for new songs"): the first pass hears only the lead vocal, and on hand-labelled
# songs puts 79% of words within 0.3 s where the careful pass puts 95% (docs/KARAOKE.md "Measuring the word
# timing"). SM_KARAOKE_AUTO_CAREFUL=0: only when someone asks.
AUTO_CAREFUL = os.environ.get("SM_KARAOKE_AUTO_CAREFUL", "1") != "0"
STOP_GRACE_S = 3.0        # a stopped careful pass has this long to tidy up (refine.py on SIGTERM) before it is killed


def careful_lanes() -> tuple[list[int], Path | None]:
    """The careful pass's own GPUs and the karaoke python that runs it there: the deployment's
    host.karaoke_careful_gpu (a CUDA index, or a list of them: a lane on each) and host.karaoke_careful_python (else
    host.karaoke_python). ([], None): the deployment has no such GPU and the careful pass shares the GPU lane, when
    no song waits to be prepared."""
    dep = smconfig.deployment()
    g = dep.host.get("karaoke_careful_gpu")
    gs = g if isinstance(g, (list, tuple)) else [g]
    out: list[int] = []
    for x in gs:
        if x is None or isinstance(x, bool) or str(x).strip() == "":
            continue
        if int(x) not in out:
            out.append(int(x))
    if not out:
        return [], None
    return out, dep.host_path("karaoke_careful_python") or dep.host_path("karaoke_python")


def prep_gpu() -> int:
    """The GPU the first pass's tools run on: host.karaoke_gpu, else 0 (CUDA's first device: they are not pinned)."""
    g = smconfig.deployment().host.get("karaoke_gpu")
    return 0 if g is None or isinstance(g, bool) or str(g).strip() == "" else int(g)


def analyse_later(sid: str, d: Path) -> None:
    """Once a song is ready (it plays meanwhile): its beat grid (tools/karaoke/beats.py, Beat This! on the backing
    track, in the show's ML venv) and its shape (utils/song_shape.py, in the show venv), both on the CPU at nice 19,
    one thread, on a thread of their own so the next song's preparation never waits. The show's clock plays the grid
    along the player (show_service/karaoke_feed.py) and the director follows the shape. Lyrics don't enter either, so
    the careful pass never redoes them. Then the song's brief (show_service/brief.py), which does read the lyrics: it
    carries what it was made from, and the show makes it again itself when the lyrics have changed since
    (karaoke_feed.brief_ahead). A failure only leaves the show on the room mic for that song."""
    dep = smconfig.deployment()
    ml_py = dep.host_path("show_ml_python", "~/.venvs/sm-show-ml/bin/python")
    show_py = dep.host_path("show_python", "~/.venvs/sm-show/bin/python")
    env = {**os.environ, "OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1", "MKL_NUM_THREADS": "1"}

    def run() -> None:
        jobs = []
        if ml_py and ml_py.exists() and not (d / "beats.json").is_file():
            jobs.append(("beats", pace.batch_cmd([str(ml_py), "-I", str(BEATS), str(d)], idle=True)))
        if show_py and show_py.exists():
            jobs.append(("shape", pace.batch_cmd([str(show_py), "-m", "utils.song_shape", sid], idle=True)))
            # its brief for the show (show_service/brief.py): the idiom, palette and section map the art director
            # performs it by, from an AI given its lyrics and shape (the local one when none answers); after the
            # shape, which it reads. A brief already there for these lyrics is kept.
            jobs.append(("brief", pace.batch_cmd([str(show_py), "-m", "show_service.brief", sid], idle=True)))
        for name, cmd in jobs:
            t0 = time.time()
            try:
                subprocess.run(cmd, check=True, capture_output=True, timeout=900, env=env, cwd=str(smconfig.REPO_ROOT))
                info(f"karaoke: {sid} {name} measured in {time.time() - t0:.0f} s")
            except Exception as e:  # noqa: BLE001  the show falls back to the room mic for this song
                info(f"karaoke: {sid} {name} not measured: {e}")

    threading.Thread(target=run, name=f"karaoke-analyse-{sid}", daemon=True).start()


def real_heard(sung: list[dict], duration: float | None) -> list[dict]:
    """What Whisper heard, if it is a real vocal (else []): its stock lines dropped, then enough words for the song's
    length."""
    import re as _re
    norm = lambda w: _re.sub(r"[^a-z ]", "", str(w.get("w") or "").lower()).strip()   # noqa: E731
    stock = set()
    for i, w in enumerate(sung):                         # the stock phrases, as consecutive words
        for phrase in STOCK_HEARD:
            parts = phrase.split()
            if [norm(x) for x in sung[i:i + len(parts)]] == parts:
                stock.update(range(i, i + len(parts)))
    words = [w for i, w in enumerate(sung) if i not in stock]
    minutes = (duration or 0) / 60.0
    if len(words) < MIN_HEARD_WORDS or (minutes and len(words) / minutes < MIN_HEARD_PER_MIN):
        return []
    return words


def mean_db(wav: Path) -> float:
    """A WAV's mean level (dBFS)."""
    import numpy as np
    import soundfile as sf
    total, n = 0.0, 0
    for block in sf.blocks(str(wav), blocksize=1 << 18, dtype="float32", always_2d=True):
        total += float(np.square(block, dtype=np.float64).sum())
        n += block.size
    return 10 * np.log10(total / n + 1e-20) if n else -200.0


def _venv_json(script: Path, args: list[str], timeout: float) -> dict:
    """Run a karaoke tool in the karaoke venv; its last stdout line is its JSON answer."""
    py = smconfig.deployment().host_path("karaoke_python")
    p = pace.run([str(py), str(script), *args], text=True, timeout=timeout)
    last = (p.stdout or "").strip().splitlines()[-1:] or [""]
    if p.returncode != 0 or not last[0].startswith("{"):
        raise RuntimeError(((p.stderr or "").strip().splitlines() or ["no output"])[-1][:300])
    return json.loads(last[0])


class Timeline:
    """One song's stages: each one's wall seconds (``t``) and what else is worth a line (``extra``: the transcribe
    tool's own seconds, the share a GPU stage ran at). A GPU stage also moves the song's pace.Progress along."""

    def __init__(self, progress: pace.Progress | None = None) -> None:
        self.t: dict[str, float] = {}
        self.extra: dict[str, float] = {}
        self.progress = progress

    @contextmanager
    def stage(self, name: str, gpu: bool = False) -> Iterator[None]:
        t0 = time.time()
        prog = self.progress if gpu else None
        if prog is not None:
            prog.begin(name)
        ok = False
        try:
            yield
            ok = True
        finally:
            if prog is not None:
                _wall, share = prog.end(learn=ok)
                self.extra[f"{name}_share"] = round(share, 2)
            self.t[name] = self.t.get(name, 0.0) + time.time() - t0

    def line(self, order: tuple[str, ...], beside: tuple[str, ...] = ()) -> str:
        """'find 1.5, download 11.0, lookups 4.0 (beside), ..., hear 14.0 (tool 11.0, share 1.0)': each stage that
        ran, in ``order``."""
        out = []
        for k in order:
            if k not in self.t:
                continue
            notes = [f"tool {self.extra[k + '_tool']:.1f}"] if k + "_tool" in self.extra else []
            if k + "_share" in self.extra:
                notes.append(f"share {self.extra[k + '_share']:.2f}")
            if k in beside:
                notes.append("beside")
            out.append(f"{k} {self.t[k]:.1f}" + (f" ({', '.join(notes)})" if notes else ""))
        return ", ".join(out)


def hear(vocal: Path, tl: Timeline | None = None) -> list[dict]:
    """What is sung, word by word: [{w, t0, t1}] in song seconds (tools/karaoke/transcribe.py). Its own seconds go
    on ``tl`` (extra hear_tool)."""
    res = _venv_json(TRANSCRIBE, ["--vocal", str(vocal)], 900)
    if tl is not None and isinstance(res.get("seconds"), (int, float)):
        tl.extra["hear_tool"] = float(res["seconds"])
    return res["words"]


def fit_lyrics(cands: list[dict], vocal: Path, duration: float | None, fallback: dict, title: str = "",
               artist: str = "", tl: Timeline | None = None) -> dict:
    """The lyrics document for a recording, timed to its own singing (docs/KARAOKE.md "Lyrics"):
    the LRCLIB upload whose words match the most of what Whisper hears, each line where it is sung; else the lines
    as heard; else (nothing heard) ``fallback``, the looked-up lyrics as they came. Then each word is timed.
    ``tl``: the stages hear, fit and words are timed on it."""
    tl = tl or Timeline()
    kept = vocal.parent / "sung.json"                    # heard before this run was cut short: not again
    try:
        sung = json.loads(kept.read_text()) if kept.is_file() else None
    except ValueError:
        sung = None
    if not isinstance(sung, list):
        with tl.stage("hear", gpu=True):
            sung = hear(vocal, tl)
        tmp = kept.with_suffix(".tmp.json")
        tmp.write_text(json.dumps(sung))
        tmp.replace(kept)
    doc = None
    with tl.stage("fit"):
        sung = real_heard(sung, duration)                # stock lines and stray words aren't singing
        if sung:
            best, lines, stats = lyr.best_fit(cands, sung, duration, title, artist)
            if best is not None:
                doc = {"kind": "synced", "source": "fitted", "lrclib_id": best.get("lrclib_id"), "fit": stats,
                       "lines": lines}
            else:
                doc = {"kind": "synced", "source": "heard", "fit": stats, "lines": lyr.lines_from_sung(sung)}
    if doc is None:
        return fallback
    try:
        with tl.stage("words", gpu=True):
            try:                         # the whole lyrics at once, what was heard beside them (3 Dec)
                add_word_times(doc["lines"], vocal, 0.0, heard=sung)
            except ToolEnded:
                raise
            except Exception as e:  # noqa: BLE001  (then line by line, each where the fit has it)
                info(f"karaoke: timing the whole lyrics at once failed ({e}): line by line")
                add_word_times(doc["lines"], vocal, 0.0)
        for ln in doc["lines"]:          # the line starts with its first word, as the aligner places it
            w = next((x for x in ln.get("words") or [] if x), None)
            if w and w["t0"] < ln["end"]:
                ln["start"] = round(w["t0"], 3)
        for a, b in zip(doc["lines"], doc["lines"][1:]):
            b["start"] = max(b["start"], a["start"])
            a["end"] = min(a["end"], b["start"]) if b["start"] > a["start"] else a["end"]
    except Exception as e:  # noqa: BLE001  (lines then sweep evenly)
        info(f"karaoke: word timing skipped: {e}")
    return doc


def audio_seconds(f: Path) -> float | None:
    """The file's exact length: the player's clock ends the song here."""
    try:
        out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(f)],
                             capture_output=True, text=True, timeout=30).stdout.strip()
        return round(float(out), 3)
    except (ValueError, OSError, subprocess.TimeoutExpired):
        return None


class ToolEnded(RuntimeError):
    """A karaoke tool was ended from outside (a signal: the song gave way, or was restarted), not by a fault of
    its own: nothing to try another way."""


def add_word_times(lines: list[dict], vocal: Path, shift: float, heard: list[dict] | None = None) -> None:
    """Each synced line gets ``words``: one {t0, t1} (or None) per space-separated token of its text, in line time
    (tools/karaoke/align.py, in the karaoke venv: the vocal force-aligned to the words). Lines it couldn't time keep
    none and sweep evenly. With ``heard`` (what Whisper heard on this vocal, the lines fitted to it, shift 0) the
    whole lyrics are timed at once and a line goes where its words are, which may not be where the fit had it
    (lyrics.place_at_words; docs/KARAOKE.md "Measuring the word timing"); else each line where it is."""
    py = smconfig.deployment().host_path("karaoke_python")
    files = []
    for doc in (lines, heard):
        if doc is not None:
            with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
                json.dump(doc, f)
                files.append(f.name)
    try:
        p = pace.run([str(py), str(ALIGN), "--vocal", str(vocal), "--lines", files[0]]
                     + (["--heard", files[1]] if heard is not None else ["--shift", str(shift)]),
                     text=True, timeout=600)
    finally:
        for f in files:
            Path(f).unlink(missing_ok=True)
    last = (p.stdout or "").strip().splitlines()[-1:] or [""]
    if p.returncode < 0:
        raise ToolEnded(f"ended by signal {-p.returncode}")
    if p.returncode != 0 or not last[0].startswith("{"):
        raise RuntimeError(((p.stderr or "").strip().splitlines() or ["no output"])[-1][:300])
    res = json.loads(last[0])
    if res.get("whole"):
        if not any(res.get("lines") or []):
            raise RuntimeError("no line could be timed")
        n = lyr.place_at_words(lines, res.get("lines") or [])
        info(f"karaoke: word timing {n}/{len(lines)} lines in {res.get('seconds')} s, the whole lyrics at once "
             f"{res.get('align')}")
        return
    for ln, words in zip(lines, res.get("lines") or []):
        if words:
            ln["words"] = words
            ends = [w["t1"] for w in words if w]
            if ends and ln.get("end") is not None:
                ln["end"] = round(max(ln["end"], ends[-1] + 0.2), 3)
    info(f"karaoke: word timing {sum(1 for w in res.get('lines') or [] if w)}/{len(lines)} lines in {res.get('seconds')} s")


def _stop_tool(p: subprocess.Popen, reader: threading.Thread, grace: float | None = None) -> None:
    """End a tool started in a session of its own (pace.popen(start_new_session=True)): SIGTERM to it (refine.py
    tidies up: its separator stopped, its work folder gone), then, after ``grace``, SIGKILL to its whole group."""
    try:
        p.terminate()
    except OSError:
        pass
    reader.join(STOP_GRACE_S if grace is None else grace)
    try:                                         # whatever of its group is left (a separator it started)
        os.killpg(p.pid, signal.SIGKILL)
    except OSError:
        pass
    reader.join(5)


class GaveWay(Exception):
    """A Library-only song's GPU stage was stopped for a song someone queued to sing (Worker.give_way)."""


class Restarted(Exception):
    """The song's preparation was restarted (Worker.restart) while this run had it."""


def _tool_pids(match: str, orphans_only: bool = False, tools: tuple[str, ...] = ()) -> list[int]:
    """The processes whose command line names ``match`` (a song's folder, or the songs' root): the karaoke tools this
    worker started (yt-dlp, the separator, Whisper, the aligner, ffmpeg). ``orphans_only``: those left without their
    Flask (parent 1). ``tools``: only those running one of these scripts."""
    out = []
    for proc in Path("/proc").iterdir():
        if not proc.name.isdigit() or int(proc.name) == os.getpid():
            continue
        try:
            cmd = (proc / "cmdline").read_bytes().replace(b"\0", b" ").decode("utf-8", "replace")
            if match not in cmd or (tools and not any(t in cmd for t in tools)):
                continue
            if orphans_only and int((proc / "stat").read_text().rsplit(")", 1)[1].split()[1]) != 1:
                continue
            out.append(int(proc.name))
        except (OSError, ValueError, IndexError):
            continue
    return out


def _end(pids: list[int]) -> None:
    for pid in pids:
        try:
            os.kill(pid, signal.SIGTERM)
        except OSError:
            pass


class Duets:
    """Who sings which line of a duet (karaoke/duet.py; docs/KARAOKE.md "Duets"), one song at a time on a thread of
    its own: every ready song once (its verdict kept in duet.json for the lyrics it was made from), and again when
    its lyrics change. The AI is asked first; only a song it knows as a duet is listened to (tools/karaoke/voices.py
    on the CPU at nice 19, a minute or three a song). No AI answer: nothing saved, asked again at the next start."""

    def __init__(self, store: Store):
        self.store = store
        self.want_ids: list[str] = []
        self.cv = threading.Condition()
        self.thread: threading.Thread | None = None

    def want(self, sid: str) -> None:
        with self.cv:
            if sid not in self.want_ids:
                self.want_ids.append(sid)
            self.cv.notify()

    def start(self) -> None:
        if self.thread and self.thread.is_alive():
            return
        with self.store.lock:
            ids = [k for k, s in self.store.s["songs"].items() if s.get("status") == "ready"]
        for sid in ids:
            if self._stale(sid):
                self.want(sid)
            else:                                        # the song's fields as its saved verdict says now
                song, lines = self._lines(sid)
                have = duet_mod.load(song_dir(sid), lines) if lines else None
                if have is not None:
                    self._note(sid, have, bump=False)
        self.thread = threading.Thread(target=self._loop, name="karaoke-duets", daemon=True)
        self.thread.start()

    def _lines(self, sid: str) -> tuple[dict | None, list]:
        with self.store.lock:
            song = self.store.s["songs"].get(sid)
            song = dict(song) if song else None
        lyr_doc = (song or {}).get("lyrics") or {}
        return song, (list(lyr_doc.get("lines") or []) if lyr_doc.get("kind") == "synced" else [])

    def _stale(self, sid: str) -> bool:
        song, lines = self._lines(sid)
        return bool(song and len(lines) >= 8 and duet_mod.load(song_dir(sid), lines) is None)

    def _loop(self) -> None:
        while True:
            with self.cv:
                while not self.want_ids:
                    self.cv.wait(timeout=60)
                sid = self.want_ids.pop(0)
            try:
                self.one(sid)
            except Exception as e:  # noqa: BLE001  the song shows as one voice
                error(f"karaoke: {sid} duet not worked out: {e}\n{traceback.format_exc()}")

    def one(self, sid: str) -> None:
        song, lines = self._lines(sid)
        if not song or song.get("status") != "ready" or len(lines) < 8:
            return
        d = song_dir(sid)
        have = duet_mod.load(d, lines)
        if have is not None:
            self._note(sid, have, bump=False)
            return
        prior, model = duet_mod.ask(song, lines)
        if prior is None:
            info(f"karaoke: {sid} duet: no AI answer ({model})")
            return
        heard: list = []
        if prior["duet"]:
            with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
                json.dump([{k: x.get(k) for k in ("start", "end", "words")} for x in lines], f)
                lines_file = f.name
            try:
                py = smconfig.deployment().host_path("karaoke_python")
                p = subprocess.run(pace.batch_cmd([str(py), str(VOICES), "--dir", str(d), "--lines", lines_file], idle=True),
                                   capture_output=True, text=True, timeout=1800,
                                   env={**os.environ, "OMP_NUM_THREADS": "2"})
                last = (p.stdout or "").strip().splitlines()[-1:] or [""]
                if p.returncode != 0 or not last[0].startswith("{"):
                    raise RuntimeError(((p.stderr or "").strip().splitlines() or ["no output"])[-1][:300])
                heard = json.loads(last[0]).get("lines") or []
                tmp = d / "voices.tmp.json"              # kept: a better decide can judge it again without listening
                tmp.write_text(json.dumps({"made_from": duet_mod.key(lines), "lines": heard}))
                tmp.replace(d / "voices.json")
            finally:
                Path(lines_file).unlink(missing_ok=True)
        _, now = self._lines(sid)
        if duet_mod.key(now) != duet_mod.key(lines):    # the lyrics changed meanwhile: again, for the new ones
            self.want(sid)
            return
        texts = [str(x.get("text") or "") for x in lines]
        tags = [duet_mod.text_tag(t, prior["voices"]) for t in texts]
        v = duet_mod.decide(len(lines), prior, heard, tags, texts)
        v["ai"] = {"duet": prior["duet"], "voices": prior["voices"], "parts": prior["parts"],
                   "echoes": {str(i): e for i, e in (prior.get("echoes") or {}).items()}}
        saved = duet_mod.save(d, v, lines, by=model or "ai")
        info(f"karaoke: {sid} duet: {'yes' if v['duet'] else 'no'}{'' if v['shown'] or not v['duet'] else ', parts not shown'}"
             f" ({v['why']})")
        self._note(sid, saved, bump=bool(v["shown"]))

    def _note(self, sid: str, v: dict, bump: bool) -> None:
        """The verdict on the song (its tag, the Karaoke page), and new lyrics for the screens when it is a duet."""
        parts = v.get("parts") or []
        found = {"found": bool(v.get("duet")), "shown": bool(v.get("shown")),
                 "voices": [x.get("name") for x in v.get("voices") or []],
                 "lines": {k: parts.count(k) for k in ("A", "B", "both")}, "why": v.get("why")}
        with self.store.lock:
            song = self.store.s["songs"].get(sid) or {}
            if song.get("duet") == found and not bump:
                return
            rev = int(song.get("lyrics_rev") or 0) + (1 if bump else 0)
        self.store.update_song(sid, duet=found, lyrics_rev=rev)


#: Library-only songs fetched ahead of the GPU at most (a song queued to sing is always fetched as soon as it can be).
AHEAD = 2
#: The stages of the timing line, in order (``beside``: run alongside the others, not adding to the total).
TIMELINE = ("find", "download", "lookups", "wav", "gpu_wait", "separate", "lead", "hear", "fit", "words", "encode",
            "finish")
BESIDE = ("lookups", "encode")


class Prep:
    """One song on its way through the lanes: what the CPU lane found for the GPU lane, and its timeline."""

    def __init__(self, sid: str, d: Path) -> None:
        self.sid, self.d = sid, d
        self.t0 = time.time()
        self.meta: dict = {}
        self.found: dict | None = None
        self.cands: list[dict] = []
        self.lyrics_doc: dict = {"kind": "none", "lines": []}
        self.stems = False
        self.wav = d / "source.wav"
        self.staged_at: float | None = None
        self.progress: pace.Progress | None = None
        self.tl = Timeline()
        self.encoder: threading.Thread | None = None
        self.encode_error: BaseException | None = None
        self.gave_way: str | None = None                 # the queued song its GPU stage was stopped for
        self.gave_way_n = 0

    @property
    def length(self) -> float | None:
        return self.meta.get("duration")


class Worker:
    def __init__(self, store: Store):
        self.store = store
        self.current: str | None = None                  # the song on the GPU lane (or its careful pass)
        self.careful_on: dict[int, str] = {}             # the song on each careful lane, by the lane's GPU
        self.careful_gpus: list[int] = []                # the careful lanes' GPUs (careful_lanes), set when the lanes start
        self.careful_python: Path | None = None
        self.careful_pick = threading.Lock()             # one lane at a time picks its next song
        self.lk = threading.Condition()                  # guards staged, busy, _restart, _hurried
        self.staged: dict[str, Prep] = {}                # fetched, waiting for the GPU
        self.busy: set[str] = set()                      # every song in a lane: fetching, staged, on the GPU, finishing
        self.finishing: set[str] = set()                 # past the GPU, waiting for its encodes
        self.on_gpu: Prep | None = None
        self._restart: set[str] = set()                  # songs whose run is being restarted (restart)
        self._hurried: set[str] = set()                  # flat out until ready (pace.must_hurry said so once)
        self.est = pace.Estimates(Path(store.path).parent / "prep_estimates.json")
        self.threads: list[threading.Thread] = []
        self.duets = Duets(store)

    def restart(self, sid: str) -> bool:
        """Prepare the song again from nothing (owner, 26 Nov: "I currently have no way to restart an extraction. it's
        just stuck"): the step it is on ends (its tool's process), its files go, and it waits its turn afresh. False
        for no such song."""
        with self.store.lock:
            if sid not in self.store.s["songs"]:
                return False
        with self.lk:
            waiting = self.staged.pop(sid, None) is not None    # fetched, nothing running for it
            if waiting:
                self.busy.discard(sid)
            running = (sid in self.busy or sid == self.current
                       or sid in self.careful_on.values())             # its careful pass too
            if running:
                self._restart.add(sid)
        if running:
            _end(_tool_pids(str(song_dir(sid))))        # the run stops at its next step, then _leave clears it
            self.store.update_song(sid, detail="restarting", error=None)
            return True
        self._clear(sid)
        return True

    def _clear(self, sid: str) -> None:
        d = song_dir(sid)
        if d.is_dir():
            shutil.rmtree(d, ignore_errors=True)
        self.store.update_song(sid, status="queued", detail="", error=None, source_url=None, video_id=None,
                               lyrics=None, audio_s=None, offset_ms=0, ready_at=None, refine=None,
                               duet=None)

    def start(self) -> None:
        if self.threads and all(t.is_alive() for t in self.threads):
            return
        # A Flask that went (a restart) leaves its tools running on their own: end them; their songs carry on here.
        left = _tool_pids(str(song_dir("x").parent), orphans_only=True)
        if left:
            info(f"karaoke: ending {len(left)} tool process(es) a previous Flask left running")
            _end(left)
        self.start_lanes()
        self.duets.start()

    def start_lanes(self) -> None:
        self.careful_gpus, self.careful_python = careful_lanes()
        self.threads = [threading.Thread(target=self._cpu_loop, name="karaoke-fetch", daemon=True),
                        threading.Thread(target=self._gpu_loop, name="karaoke-gpu", daemon=True)]
        for g in self.careful_gpus:
            info(f"karaoke: the careful pass has its own lane on GPU {g} (while no screen renders there), at "
                 f"{pace.CAREFUL_LANE_SHARE:.0%} of it")
            self.threads.append(threading.Thread(target=self._careful_loop, args=(g,), name=f"karaoke-careful-{g}",
                                                 daemon=True))
        for t in self.threads:
            t.start()

    # ------------------------------------------------------------ the lanes
    def _leave(self, sid: str) -> None:
        """The song is out of the lanes (ready, failed, merged or restarted)."""
        with self.lk:
            self.busy.discard(sid)
            self.finishing.discard(sid)
            self._hurried.discard(sid)
            restarted = sid in self._restart
            self._restart.discard(sid)
            self.lk.notify_all()
        if restarted:                                    # restarted mid-run: from nothing, now this run has stopped
            self._clear(sid)

    def _failed(self, sid: str, e: BaseException) -> None:
        if isinstance(e, Restarted) or sid in self._restart:   # its step was ended by a restart: it goes again
            info(f"karaoke: {sid} restarted")
        elif isinstance(e, SourceError):
            self.store.update_song(sid, status="failed", error=str(e), detail="")
            info(f"karaoke: {sid} failed: {e}")
        else:
            self.store.update_song(sid, status="failed", error=f"Something went wrong: {e}", detail="")
            error(f"karaoke: {sid} crashed: {e}\n{traceback.format_exc()}")

    def need_order(self, sids: list[str]) -> list[str]:
        """``sids`` in the order their turns come: the songs queued to sing first, in queue order (Play now on one
        being prepared has put it at the top), then the Library-only ones, oldest first (store.next_job's rule)."""
        with self.store.lock:
            pos: dict[str, int] = {}
            for i, e in enumerate(self.store.to_come()):
                pos.setdefault(e["song_id"], i)
            songs = self.store.s["songs"]
            return sorted(sids, key=lambda k: (pos.get(k, 10_000), (songs.get(k) or {}).get("created_at") or 0))

    def next_fetch(self) -> dict | None:
        """The song the CPU lane takes next (store.next_job), or None: nothing waits, or it is a Library-only song and
        AHEAD songs already wait for the GPU."""
        with self.store.lock:
            job = self.store.next_job()
            if job is None:
                return None
            to_sing = any(e["song_id"] == job["id"] for e in self.store.to_come())
        with self.lk:
            if job["id"] in self.busy or (not to_sing and len(self.staged) >= AHEAD):
                return None
            self.busy.add(job["id"])
        return job

    def next_gpu(self) -> Prep | None:
        """The fetched song whose turn is soonest, taken off the staged ones; a Sonos track nobody queued is left
        waiting while a screen renders on the first pass's GPU (held_back)."""
        with self.lk:
            sids = list(self.staged)
        if not sids:
            return None
        sids = [k for k in sids if not self.held_back(k)]
        if not sids:
            return None
        first = self.need_order(sids)[0]
        with self.lk:
            return self.staged.pop(first, None)

    def held_back(self, sid: str) -> bool:
        """A song prepared only because the Sonos played it (request.origin "sonos", room_song.py) and not queued to
        sing waits while a stream session renders on the first pass's GPU (prep_gpu): the soak test of 4 Dec saw the
        south TV drop hundreds of frames each time a Party track was prepared beside it on GPU 0, for a song ready
        only in its last 30-40 s. It is prepared when that GPU is free. A song queued to sing never waits."""
        with self.store.lock:
            song = self.store.s["songs"].get(sid) or {}
            if (song.get("request") or {}).get("origin") != "sonos":
                return False
            if any(e["song_id"] == sid for e in self.store.to_come()):
                return False
        gpu = prep_gpu()
        if not pace.gpu_busy(gpu):
            return False
        detail = f"waiting for GPU {gpu}: a screen is live on it"
        if song.get("detail") != detail:
            info(f"karaoke: {sid} (a Sonos track, not queued to sing) waits: a screen renders on GPU {gpu}")
            self.store.update_song(sid, detail=detail)
        return True

    def prep_wanted(self) -> bool:
        """A song is waiting to be prepared or being prepared: the careful pass gives way."""
        with self.lk:
            if self.busy:
                return True
        with self.store.lock:
            return any(s.get("status") in WORKING for s in self.store.s["songs"].values())

    def _cpu_loop(self) -> None:
        while True:
            job = self.next_fetch()
            if job is None:
                with self.store.lock:
                    self.store.changed.wait(timeout=5)
                continue
            self.fetch_one(job)

    def fetch_one(self, job: dict) -> None:
        sid = job["id"]
        try:
            p = self.fetch(job)
            if p is not None and sid in self._restart:
                raise Restarted()
        except Exception as e:  # noqa: BLE001
            self._failed(sid, e)
            self._leave(sid)
            return
        if p is None:                                    # it was a song the library has
            self._leave(sid)
            return
        p.staged_at = time.time()
        self.store.update_song(sid, status="separating", detail="waiting its turn to remove the lead vocal")
        with self.lk:
            self.staged[sid] = p
            self.lk.notify_all()

    def _gpu_loop(self) -> None:
        while True:
            p = self.next_gpu()
            careful = None
            if p is None:
                shared = not self.careful_gpus               # (else the careful lanes have their own GPUs)
                careful = None if not shared or self.prep_wanted() else self.store.next_refine()
                if careful is None:
                    with self.lk:                            # (staged but held back: look again in 2 s)
                        self.lk.wait(timeout=5 if not self.staged else 2)
                    continue
            if p is not None:
                self.gpu_one(p)
            else:
                self.careful_one(careful)

    # ------------------------------------------------------------ the careful pass's own lane (host.karaoke_careful_gpu)
    def _careful_loop(self, gpu: int) -> None:
        while True:
            try:
                did = self.careful_step(gpu)
            except Exception as e:  # noqa: BLE001  never let the lane die
                error(f"karaoke: careful lane: {e}\n{traceback.format_exc()}")
                did = "busy"
            if did == "idle":
                with self.store.lock:
                    self.store.changed.wait(timeout=5)
            elif did == "busy":
                time.sleep(CAREFUL_POLL_S)

    def careful_blocked(self, gpu: int) -> str | None:
        """Why the careful lane on ``gpu`` may not run now: a stream session renders there, or (on the first pass's
        GPU) a song is being prepared or waits to be. None: it may."""
        if pace.gpu_busy(gpu):
            return "a screen is live on it"
        if gpu == prep_gpu() and self.prep_wanted():
            return "a song is being prepared on it"
        return None

    def careful_step(self, gpu: int | None = None) -> str:
        """One look by the careful lane on ``gpu`` (None: the first lane's): "idle" (no song waits for its careful
        pass that another lane hasn't taken), "busy" (one waits, but the lane may not run, careful_blocked: the song
        says so and waits) or "ran" (a careful pass ran, to its end or until the lane had to give way)."""
        gpu = self.careful_gpus[0] if gpu is None else gpu
        why = self.careful_blocked(gpu)
        with self.careful_pick:
            job = self.store.next_refine(skip=set(self.careful_on.values()))
            if job is not None and why is None:
                self.careful_on[gpu] = job["id"]
        if job is None:
            return "idle"
        if why is not None:
            r = job.get("refine") or {}
            if not str(r.get("detail") or "").startswith("waiting for GPU"):   # (said once: not by each lane in turn)
                info(f"karaoke: {job['id']} careful pass waits for GPU {gpu}: {why}")
                self.store.update_song(job["id"], refine={**r, "detail": f"waiting for GPU {gpu}: {why}"})
            return "busy"
        self.careful_one(job, gpu=gpu)
        return "ran"

    def gpu_one(self, p: Prep, finish_beside: bool = True) -> None:
        """The song's GPU stages on this lane; its finish (the encodes' end, lyrics.json, ready) on a thread of its
        own, so the next song takes the GPU at once."""
        sid = p.sid
        self.current, self.on_gpu = sid, p
        pace.current, pace.current_nice = (lambda: self.share_tick(p)), pace.NICE
        try:
            self.gpu(p)
        except Exception as e:  # noqa: BLE001
            if p.gave_way and sid not in self._restart:  # stopped for a song someone queued: it waits again
                self._wait_again(p)
            else:
                self._failed(sid, e)
                self._leave(sid)
            return
        finally:
            self.current, self.on_gpu = None, None
            pace.current = pace.flat_out
        with self.lk:
            self.finishing.add(sid)
        if finish_beside:
            threading.Thread(target=self.finish_one, args=(p,), name=f"karaoke-finish-{sid}", daemon=True).start()
        else:
            self.finish_one(p)

    def finish_one(self, p: Prep) -> None:
        try:
            self.finish(p)
        except Exception as e:  # noqa: BLE001
            self._failed(p.sid, e)
        finally:
            self._leave(p.sid)

    def careful_one(self, job: dict, gpu: int | None = None) -> None:
        """The careful pass over one song: on the GPU lane (``gpu`` None), or on its own lane's ``gpu``."""
        sid = job["id"]
        if gpu is None:
            self.current = sid
            pace.current, pace.current_nice = self.careful_share, pace.CAREFUL_NICE
        else:
            self.careful_on[gpu] = sid
        try:
            self.refine(job, gpu=gpu)
        except Restarted:
            info(f"karaoke: {sid} restarted")
        except Exception as e:  # noqa: BLE001  the careful pass failed: the song is as it was, still ready
            if sid in self._restart:
                info(f"karaoke: {sid} restarted")
            else:
                self.store.update_song(sid, refine={**(job.get("refine") or {}), "state": "failed",
                                                    "detail": "", "error": f"The careful pass failed: {e}"})
                error(f"karaoke: {sid} careful pass failed: {e}\n{traceback.format_exc()}")
        finally:
            if gpu is None:
                self.current = None
                pace.current, pace.current_nice = pace.flat_out, pace.NICE
            else:
                self.careful_on.pop(gpu, None)
            with self.lk:
                restarted = sid in self._restart
                self._restart.discard(sid)
            if restarted:
                self._clear(sid)

    # ------------------------------------------------------------ pace (karaoke/pace.py)
    def live(self) -> bool:
        """Something plays in real time: a stream session is live, or a song is playing."""
        return self.store.s["player"].get("state") == "playing" or pace.screens_live()

    def chain(self, sid: str) -> list[tuple[float | None, float, float]]:
        """pace.must_hurry's chain: ``sid`` (on the GPU, or about to be), then every other song waiting to be
        prepared in the order the GPU will take them: (seconds until its turn, GPU seconds left paced, seconds
        before it can reach the GPU)."""
        with self.lk:
            staged = dict(self.staged)
            running = self.on_gpu
            past = set(self.finishing)
        with self.store.lock:
            songs = self.store.s["songs"]
            others = [k for k, s in songs.items() if k != sid and (k in staged or s.get("status") in WORKING)
                      and k not in past and not (running and running.sid == k)]
            out = []
            for k in [sid, *self.need_order(others)]:
                song = songs.get(k) or {}
                if running is not None and running.sid == k and running.progress is not None:
                    left, after = running.progress.left(paced=True), 0.0
                else:
                    p = staged.get(k)
                    length = (p.length if p else None) or song.get("duration")
                    todo = pace.GPU_STAGES[1:] if p is not None and p.stems else pace.GPU_STAGES
                    left = pace.Progress(self.est, length, todo).left(paced=True)
                    after = 0.0 if p is not None else pace.FETCH_S
                out.append((self.store.needed_in(k), left, after))
            return out

    def prep_share(self, sid: str) -> float:
        """The owner's policy (pace.py): nothing live, flat out; else paced, unless the song (or one waiting behind
        it for the GPU) would then miss its turn: flat out, until it is ready."""
        if not self.live():
            return 1.0
        with self.lk:
            if sid in self._hurried:
                return 1.0
        why = pace.must_hurry(self.chain(sid))
        if why is None:
            return pace.PREP_SHARE
        with self.lk:
            self._hurried.add(sid)
        due, need = why
        info(f"karaoke: {sid} prepared flat out: a song's turn comes in {due:.0f} s and paced it would be ready in "
             f"{need:.0f} s")
        return 1.0

    def share_tick(self, p: Prep) -> float:
        """Asked every second while one of the song's GPU tools runs (pace.Paced): its share; and a Library-only song
        gives way here to a song someone queued."""
        share = self.prep_share(p.sid)
        if p.progress is not None:
            p.progress.tick(share)
        if not p.gave_way:
            first = self.queued_waiting(p)
            if first:
                self.give_way(p, first)
        return share

    # ------------------------------------------------------------ a Library-only song gives way (owner, 2 Dec)
    def queued_waiting(self, p: Prep) -> str | None:
        """When ``p`` (on the GPU) is Library only and a song someone queued to sing has been fetched and waits for
        the GPU: that song. Never for a song that is itself queued to sing (a queued one waits for a queued one)."""
        with self.store.lock:
            to_come = {e["song_id"] for e in self.store.to_come()}
        if p.sid in to_come:
            return None
        with self.lk:
            staged = list(self.staged)
        return next((k for k in self.need_order(staged) if k in to_come), None)

    def give_way(self, p: Prep, first: str) -> None:
        """Stop ``p``'s GPU tool (its stage starts again from its beginning later; the download, the WAV and every
        stage it finished are kept) so ``first`` takes the GPU at once."""
        p.gave_way = first
        with self.store.lock:
            songs = self.store.s["songs"]
            a, b = (songs.get(p.sid) or {}).get("title"), (songs.get(first) or {}).get("title")
        stage = p.progress.stage if p.progress is not None and p.progress.stage else "next stage"
        info(f"karaoke: {p.sid} ({a}, Library only) gives way on the GPU to {first} ({b}), queued to sing: its "
             f"{stage} stops and starts again after")
        self.stop_gpu_tool(p)

    def stop_gpu_tool(self, p: Prep) -> None:
        _end(_tool_pids(str(p.d), tools=(SEPARATE.name, TRANSCRIBE.name, ALIGN.name)))

    def _yield_point(self, p: Prep) -> None:
        """Between GPU stages: a Library-only song gives way before starting the next one."""
        if not p.gave_way:
            first = self.queued_waiting(p)
            if first:
                p.gave_way = first
                info(f"karaoke: {p.sid} (Library only) gives way on the GPU to {first}, queued to sing")
        if p.gave_way:
            raise GaveWay(p.gave_way)

    def _wait_again(self, p: Prep) -> None:
        p.gave_way, p.gave_way_n, p.staged_at = None, p.gave_way_n + 1, time.time()
        self.store.update_song(p.sid, status="separating", detail="gave way to a song queued to sing; waiting again")
        with self.lk:
            self.staged[p.sid] = p
            self.lk.notify_all()

    def careful_share(self) -> float:
        return pace.CAREFUL_SHARE if self.live() else 1.0

    # ------------------------------------------------------------ one song
    def step(self, sid: str, status: str, detail: str = "") -> None:
        if sid in self._restart:
            raise Restarted()
        if self.store.update_song(sid, status=status, detail=detail, error=None) is None:
            raise SourceError("The song was removed.")

    def process(self, job: dict) -> None:
        """One song start to finish on this thread (the lanes split it: fetch, gpu, finish)."""
        p = self.fetch(job)
        if p is None:
            return
        self.gpu(p)
        self.finish(p)

    def _look_up(self, p: Prep) -> None:
        """Every LRCLIB upload of the song (beside the download)."""
        t0 = time.time()
        sid, meta = p.sid, p.meta
        try:
            p.found = src.lrclib_lyrics(meta["artist"], meta["title"], meta.get("duration"))
        except Exception as e:  # noqa: BLE001  (no lyrics is not a failure: the song still plays)
            info(f"karaoke: {sid} lyrics lookup failed: {e}")
        try:
            p.cands = src.lrclib_candidates(meta["artist"], meta["title"])
        except Exception as e:  # noqa: BLE001
            info(f"karaoke: {sid} lyrics candidates failed: {e}")
        if p.found:
            p.cands = [p.found] + [c for c in p.cands if c.get("lrclib_id") != p.found.get("lrclib_id")]
        p.tl.t["lookups"] = time.time() - t0

    def fetch(self, job: dict) -> Prep | None:
        """The CPU lane's part: the recording found and downloaded, its lyrics looked up meanwhile, its audio as WAV.
        None when it turned out to be a song the library has (merged into it)."""
        sid, req = job["id"], job.get("request") or {}
        d = song_dir(sid)
        d.mkdir(parents=True, exist_ok=True)
        p = Prep(sid, d)
        # A run cut short (Flask restarted: owner, 26 Nov: "ensure graceful recovery in case flask does restart") picks
        # up after the last step it finished: each step's result is kept (the recording on the song, the download,
        # the separated stems, the encoded ones, what Whisper heard); only its separator's temp folders go.
        for t in d.glob("tmp*"):
            if t.is_dir():
                shutil.rmtree(t, ignore_errors=True)
        with self.store.lock:
            song = dict(self.store.s["songs"].get(sid) or {})

        # 1. which recording
        if song.get("source_url"):
            meta = {"url": song["source_url"], "video_id": song.get("video_id"), "title": song.get("title") or "",
                    "artist": song.get("artist") or "", "duration": song.get("duration")}
            info(f"karaoke: {sid} carries on ({meta['artist']} – {meta['title']})")
        else:
            self.step(sid, "fetching", "finding the recording")
            with p.tl.stage("find"):
                meta = self.resolve(req)
            dup = (self.store.find_existing(video_id=meta.get("video_id"), exclude=sid)
                   or self.store.find_existing(key=song_key(meta["artist"], meta["title"]), exclude=sid))
            if dup:                               # already in the library (or on its way): sing that one
                self.store.merge_into(sid, dup["id"])
                info(f"karaoke: {sid} is {dup['id']} ({dup.get('title')}), already in the library")
                return None
            self.store.update_song(sid, title=meta["title"], artist=meta["artist"], duration=meta.get("duration"),
                                   video_id=meta.get("video_id"), source_url=meta["url"])
        p.meta = meta

        # 2. the lyrics looked up beside the download (they need only the artist and title)
        look = threading.Thread(target=self._look_up, args=(p,), name=f"karaoke-lyrics-{sid}", daemon=True)
        look.start()
        try:
            stems = all((d / f"{x}.wav").is_file() for x in ("instrumental", "vocals"))
            have = [f for f in d.glob("source.*") if f.suffix not in (".part", ".ytdl") and ".tmp" not in f.name]
            if stems or have:
                audio = next((f for f in have if f.name == "source.wav"), have[0] if have else p.wav)
            else:
                self.step(sid, "fetching", "downloading")
                with p.tl.stage("download"):
                    audio = src.download_audio(meta["url"], d)
                info(f"karaoke: {sid} downloaded {meta['artist']} – {meta['title']} in {p.tl.t['download']:.0f} s")
            # Whatever came down (m4a, opus, webm), the separator gets plain WAV: its reader (libsndfile) can't open
            # m4a ("Format not recognised", 25 Nov: Pharrell Williams, Happy).
            if not stems and audio != p.wav:
                with p.tl.stage("wav"):
                    tmp = d / "source.tmp.wav"            # written aside, then named: a cut-short one never counts
                    subprocess.run(pace.batch_cmd(["ffmpeg", "-v", "error", "-y", "-i", str(audio), "-ac", "2",
                                                   "-ar", "44100", str(tmp)], nice=10),
                                   check=True, capture_output=True, timeout=300)
                    tmp.replace(p.wav)
                    audio.unlink(missing_ok=True)
            p.stems = stems
        finally:
            look.join()
        p.lyrics_doc = self.lyrics_doc(p.found, meta.get("duration"))
        return p

    def gpu(self, p: Prep) -> None:
        """The GPU lane's part: the lead vocal out (the encodes then start beside), the words heard, the lyrics fitted
        and each word timed. Reads vocals.wav; finish() removes it."""
        sid, d, wav = p.sid, p.d, p.wav
        if p.staged_at is not None:
            p.tl.t["gpu_wait"] = p.tl.t.get("gpu_wait", 0.0) + time.time() - p.staged_at
            p.staged_at = None
        if p.gave_way_n:                                 # again after giving way: what its stopped stage left goes
            for t in d.glob("tmp*"):
                if t.is_dir():
                    shutil.rmtree(t, ignore_errors=True)
            p.stems = all((d / f"{x}.wav").is_file() for x in ("instrumental", "vocals"))
            if p.encoder is not None:
                p.encoder.join()
        p.progress = p.tl.progress = pace.Progress(self.est, p.length,
                                                   pace.GPU_STAGES[1:] if p.stems else pace.GPU_STAGES)
        self.step(sid, "separating", "removing the lead vocal")
        self._yield_point(p)
        if not p.stems:
            with p.tl.stage("separate", gpu=True):
                self.separate(wav, d)
        if p.gave_way:                                   # stopped mid-separation
            raise GaveWay(p.gave_way)
        with p.tl.stage("lead"):
            self.check_lead(sid, d, wav)                 # may separate again, every voice out
        self._yield_point(p)
        p.encoder = threading.Thread(target=self._encode_both, args=(p,), name=f"karaoke-encode-{sid}", daemon=True)
        p.encoder.start()

        # the lyrics timed to this recording's own singing (vocals.wav: the encodes read it too, meanwhile)
        self.step(sid, "lyrics", "listening to the words")
        meta = p.meta
        duration = audio_seconds(d / "instrumental.wav")
        p.progress.length = duration or p.progress.length
        lyrics_doc = p.lyrics_doc
        try:
            lyrics_doc = fit_lyrics(p.cands, d / "vocals.wav", duration, lyrics_doc, meta.get("title") or "",
                                    meta.get("artist") or "", tl=p.tl)
        except Exception as e:  # noqa: BLE001  (the looked-up lyrics as they came, lined up the old way)
            if not p.gave_way:
                info(f"karaoke: {sid} hearing the words failed: {e}")
        if sid in self._restart:
            raise Restarted()
        if p.gave_way:                                   # stopped while hearing or timing the words
            raise GaveWay(p.gave_way)
        if lyrics_doc.get("source") in ("fitted", "heard"):
            self.store.update_song(sid, offset_ms=0)
            info(f"karaoke: {sid} lyrics {lyrics_doc['source']} {lyrics_doc.get('fit')}")
        elif lyrics_doc["kind"] == "synced":
            try:
                shift, conf = lyr.estimate_offset(lyr.vocal_activity(d / "vocals.wav"), lyrics_doc["lines"])
            except Exception as e:  # noqa: BLE001
                shift, conf = 0.0, 0.0
                info(f"karaoke: {sid} lyric alignment skipped: {e}")
            lyrics_doc["auto_shift_s"], lyrics_doc["auto_confidence"] = shift, round(conf, 2)
            self.store.update_song(sid, offset_ms=int(shift * 1000))
            self._yield_point(p)
            try:
                with p.tl.stage("words", gpu=True):
                    add_word_times(lyrics_doc["lines"], d / "vocals.wav", shift)
            except Exception as e:  # noqa: BLE001  (lines then sweep evenly)
                if not p.gave_way:
                    info(f"karaoke: {sid} word timing skipped: {e}")
            if p.gave_way:
                raise GaveWay(p.gave_way)
        p.lyrics_doc = lyrics_doc

    def _encode_both(self, p: Prep) -> None:
        """Both stems to AAC for the browser, at once (beside the hearing)."""
        t0 = time.time()
        errs: list[BaseException] = []

        def one(stem: str) -> None:
            try:
                if not (p.d / f"{stem}.m4a").is_file():
                    self.encode(p.d / f"{stem}.wav", p.d / f"{stem}.m4a")
            except BaseException as e:  # noqa: BLE001  (finish raises it)
                errs.append(e)
        ts = [threading.Thread(target=one, args=(x,), daemon=True) for x in ("instrumental", "vocals")]
        for t in ts:
            t.start()
        for t in ts:
            t.join()
        p.encode_error = errs[0] if errs else None
        p.tl.t["encode"] = time.time() - t0

    def finish(self, p: Prep) -> None:
        """Once the encodes are done too: lyrics.json, the WAVs gone, ready, and the timing line."""
        sid, d = p.sid, p.d
        with p.tl.stage("finish"):
            if p.encoder is not None:
                p.encoder.join()
            if p.encode_error is not None:
                raise p.encode_error
            if sid in self._restart:
                raise Restarted()
            self.store.update_song(sid, audio_s=audio_seconds(d / "instrumental.m4a"))
            lyrics_doc = p.lyrics_doc
            (d / "lyrics.json").write_text(json.dumps(lyrics_doc))
            for stem in ("instrumental", "vocals"):       # everything that reads them is done
                (d / f"{stem}.wav").unlink(missing_ok=True)
            p.wav.unlink(missing_ok=True)
        now = time.time()
        careful = {}
        if AUTO_CAREFUL and lyrics_doc["kind"] == "synced" and lyrics_doc["lines"]:
            careful = {"refine": {"state": "waiting", "detail": "", "error": None, "asked_at": now, "note": None,
                                  "times": 1, "auto": True}}
        song = self.store.update_song(sid, status="ready", detail="", ready_at=now,
                                      lyrics={"kind": lyrics_doc["kind"], "lines": lyrics_doc["lines"]}, **careful)
        info(f"karaoke: {sid} ready ({lyrics_doc['kind']} lyrics, {lyrics_doc.get('source', 'as looked up')})")
        with self.lk:
            hurried = sid in self._hurried
        shares = [v for k, v in p.tl.extra.items() if k.endswith("_share")]
        how = "flat out (needed soon)" if hurried else "paced" if shares and min(shares) < 0.95 else "flat out"
        asked = (song or {}).get("created_at")
        length = (p.progress.length if p.progress else None) or p.length or 0
        info(f"karaoke: {sid} prep timing {now - p.t0:.1f} s"
             + (f" ({now - asked:.0f} s since asked)" if asked else "")
             + f", {length:.0f} s song, {how}: " + p.tl.line(TIMELINE, BESIDE)
             + (f"; gave way {p.gave_way_n}x" if p.gave_way_n else ""))
        analyse_later(sid, d)
        self.duets.want(sid)

    # ------------------------------------------------------------ the careful pass (docs/KARAOKE.md)
    def refine(self, song: dict, gpu: int | None = None) -> None:
        """A ready song referred because its lyrics were off: tools/karaoke/refine.py takes every voice out (the
        choir and backing vocals too), hears it, and times the whole lyrics against it at once; the result replaces
        the lyrics if its lines start where their words were heard (lyrics.agreement), and the first pass's are kept
        beside it (lyrics.first.json: Undo). Gives way to a song waiting to be prepared: it ends and waits again. On its
        own lane (``gpu``) it gives way only to a stream session starting on that GPU."""
        sid, d = song["id"], song_dir(song["id"])
        r = dict(song.get("refine") or {})
        mark = lambda **kw: self.store.update_song(sid, refine={**r, **kw})       # noqa: E731
        try:
            doc = json.loads((d / "lyrics.json").read_text())
        except (OSError, ValueError):
            doc = {"kind": "none", "lines": []}
        title, artist = song.get("title") or "", song.get("artist") or ""
        given = lyr.careful_input(doc.get("lines") or [], title, artist)
        upload = doc.get("lrclib_id")
        try:
            lead = json.loads((d / "sung.json").read_text())
            lead_heard = real_heard(lead if isinstance(lead, list) else [], audio_seconds(d / "instrumental.m4a"))
        except (OSError, ValueError):
            lead_heard = []
        fitted = None                                    # the upload it has, fitted again: how each line was placed
        if doc.get("source") in ("fitted", "careful"):   # the upload chosen again, by what best_fit weighs now
            try:
                best, lines, _ = lyr.best_fit(src.lrclib_candidates(artist, title), lead_heard,
                                              audio_seconds(d / "instrumental.m4a"), title, artist) if lead_heard else (None, [], {})
                if best is not None and best.get("lrclib_id") != upload:
                    info(f"karaoke: {sid} careful pass: upload {best.get('lrclib_id')} fits better than {upload}")
                    given, upload = lyr.careful_input(lines, title, artist), best.get("lrclib_id")
                elif best is not None:
                    fitted = lines
            except Exception as e:  # noqa: BLE001  (offline, LRCLIB down: the lines it has)
                info(f"karaoke: {sid} careful pass: uploads not looked at again ({e})")
        if doc.get("source") == "careful" and upload == doc.get("lrclib_id"):
            try:                                            # this pass's own earlier times are no second opinion
                first_lines = lyr.careful_input(json.loads((d / "lyrics.first.json").read_text()).get("lines") or [],
                                                title, artist)
            except (OSError, ValueError):
                first_lines = None
            given = lyr.careful_opinion(given, first_lines)
        given = lyr.careful_evidence(given, fitted, lead_heard)   # the first pass's guesses are no second opinion
        texts = [x["text"] for x in given]
        if not texts or not (d / "vocals.m4a").is_file():
            mark(state="failed", detail="", error="There are no lyrics to time." if not texts else "The song's files are gone.")
            return
        for t in d.glob("tmp-refine-*"):               # a pass that was killed before it could tidy up
            shutil.rmtree(t, ignore_errors=True)
        mark(state="working", detail="taking every voice out, then timing each word", started_at=time.time(), error=None)
        info(f"karaoke: {sid} careful pass over its lyrics ({len(texts)} lines)")
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
            json.dump(given, f)
            lines_file = f.name
        dur = audio_seconds(d / "instrumental.m4a")
        try:
            res = self._run_yielding(sid, [str(REFINE), "--dir", str(d), "--lines", lines_file, "--repeats"]
                                     + (["--duration", str(dur)] if dur else []), 2400, gpu=gpu)
        finally:
            Path(lines_file).unlink(missing_ok=True)
        if res is None and gpu is not None:              # its lane had to give way: again when the GPU is free
            why = self.careful_blocked(gpu) or "a screen is live on it"
            mark(state="waiting", detail=f"waiting for GPU {gpu}: {why}")
            info(f"karaoke: {sid} careful pass stopped on GPU {gpu}: {why}; it starts again after")
            return
        if res is None:                                   # a song came to be prepared: it goes first, this waits
            mark(state="waiting", detail="after the songs being prepared")
            info(f"karaoke: {sid} careful pass gave way to a song being prepared")
            return
        tmp = d / "sung_voices.tmp.json"
        tmp.write_text(json.dumps(res.get("heard") or []))
        tmp.replace(d / "sung_voices.json")
        try:
            lead = json.loads((d / "sung.json").read_text())
        except (OSError, ValueError):
            lead = []
        heard = lyr.merge_heard(real_heard(lead if isinstance(lead, list) else [], dur),
                                real_heard(res.get("heard") or [], dur))
        repeat = None
        if isinstance(res.get("texts"), list) and len(res["texts"]) == len(res.get("lines") or []):
            texts, repeat = [str(t) for t in res["texts"]], res.get("repeat")   # with the repeats it wrote in
        new = lyr.careful_lines(texts, res.get("lines") or [], dur, repeat)
        ag = lyr.agreement(new, texts, heard)
        info(f"karaoke: {sid} careful pass: {len(new)}/{len(texts)} lines, agreement {ag}, {res.get('seconds')} s"
             + (f" on GPU {gpu}" if gpu is not None else "") + (f" {res['stages']}" if res.get("stages") else "")
             + (f" heard by {res['engine']}" if res.get("engine") else "")
             + (f" aligned {res['align']}" if res.get("align") else ""))
        if len(new) < 0.8 * len(texts) or (ag["heard"] >= 5 and (ag["share"] or 0) < lyr.CAREFUL_MIN_AGREE):
            mark(state="no_better", detail="", agreement=ag, done_at=time.time(),
                 error="The careful pass didn't fit the singing better: the lyrics are as they were.")
            return
        first = d / "lyrics.first.json"
        if not first.is_file():
            shutil.copy(d / "lyrics.json", first)
        out = {"kind": "synced", "source": "careful", "lrclib_id": upload, "fit": doc.get("fit"),
               "careful": ag, "first_source": doc.get("first_source") or doc.get("source"), "lines": new}
        tmp = d / "lyrics.tmp.json"
        tmp.write_text(json.dumps(out))
        tmp.replace(d / "lyrics.json")
        with self.store.lock:
            rev = int((self.store.s["songs"].get(sid) or {}).get("lyrics_rev") or 0) + 1
        self.store.update_song(sid, lyrics={"kind": "synced", "lines": new}, lyrics_rev=rev, offset_ms=0,
                               user_offset_ms=0, refine={**r, "state": "done", "detail": "", "error": None,
                                                         "agreement": ag, "done_at": time.time(),
                                                         "seconds": res.get("seconds")})
        self.duets.want(sid)

    def undo_refine(self, sid: str) -> bool:
        """The first pass's lyrics back (lyrics.first.json). False when there is nothing to undo."""
        d = song_dir(sid)
        first = d / "lyrics.first.json"
        if not first.is_file() or sid == self.current or sid in self.careful_on.values():
            return False
        doc = json.loads(first.read_text())
        tmp = d / "lyrics.tmp.json"
        tmp.write_text(json.dumps(doc))
        tmp.replace(d / "lyrics.json")
        first.unlink()
        with self.store.lock:
            song = self.store.s["songs"].get(sid) or {}
            rev = int(song.get("lyrics_rev") or 0) + 1
            r = dict(song.get("refine") or {})
        self.store.update_song(sid, lyrics={"kind": doc.get("kind"), "lines": doc.get("lines") or []}, lyrics_rev=rev,
                               user_offset_ms=0, refine={**r, "state": "undone", "detail": "", "error": None})
        self.duets.want(sid)
        return True

    def _run_yielding(self, sid: str, args: list[str], timeout: float, gpu: int | None = None) -> dict | None:
        """A karaoke tool in the karaoke venv, its last stdout line as JSON; None if it was ended because a song came
        to be prepared (that goes first), or, on the careful lane's own ``gpu`` (pinned there, CUDA_VISIBLE_DEVICES),
        because a stream session started on that GPU (or, on the first pass's GPU, a song came to be prepared:
        careful_blocked); there it has pace.CAREFUL_LANE_SHARE of the GPU. A restart of the song ends it too
        (Restarted)."""
        if gpu is None:
            py = smconfig.deployment().host_path("karaoke_python")
            kw: dict = {}
            stop = self.prep_wanted
        else:
            py = self.careful_python or smconfig.deployment().host_path("karaoke_python")
            kw = {"share": pace.careful_lane_share, "nice": pace.CAREFUL_NICE,
                  "env": {**os.environ, "CUDA_VISIBLE_DEVICES": str(gpu)}}
            stop = lambda: self.careful_blocked(gpu) is not None   # noqa: E731
        p = pace.popen([str(py), *args], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                       start_new_session=True, **kw)
        out: dict[str, str] = {}
        reader = threading.Thread(target=lambda: out.update(zip(("o", "e"), p.communicate())), daemon=True)
        reader.start()
        t_end = time.time() + timeout
        while reader.is_alive():
            reader.join(1.0)
            if sid in self._restart:
                _stop_tool(p, reader)
                raise Restarted()
            if stop() or time.time() > t_end:
                _stop_tool(p, reader)
                if time.time() > t_end:
                    raise RuntimeError("the careful pass took too long")
                return None
        last = (out.get("o") or "").strip().splitlines()[-1:] or [""]
        if p.returncode != 0 or not last[0].startswith("{"):
            raise RuntimeError(((out.get("e") or "").strip().splitlines() or ["no output"])[-1][:300])
        return json.loads(last[0])

    def resolve(self, req: dict) -> dict:
        kind = req.get("kind")
        if kind in ("youtube", "url"):
            v = src.ytdlp_info(req["url"])
            return {**v, "url": v["url"]}
        if kind == "spotify":
            t = src.spotify_track(req["url"])
        elif kind == "lrclib":
            t = {"artist": req.get("artist") or "", "title": req.get("title") or "", "duration": req.get("duration")}
        elif kind == "text":
            hits = src.lrclib_search(req["q"], limit=1)
            if hits:
                t = {"artist": hits[0]["artist"], "title": hits[0]["title"], "duration": hits[0]["duration"]}
            else:                                          # not in LRCLIB: take YouTube's best guess, no lyrics
                a, ti = src.split_video_title(req["q"], "")
                t = {"artist": a if a != ti else "", "title": ti, "duration": None}
        else:
            raise SourceError(f"Unknown request kind {kind!r}.")
        v = src.best_video(t["artist"], t["title"], t.get("duration"))
        return {"video_id": v["video_id"], "url": v["url"], "artist": t["artist"] or v.get("channel") or "",
                "title": t["title"], "duration": t.get("duration") or v.get("duration")}

    @staticmethod
    def lyrics_doc(found: dict | None, duration: float | None) -> dict:
        if not found:
            return {"kind": "none", "lines": []}
        if found["kind"] == "synced":
            return {"kind": "synced", "lrclib_id": found.get("lrclib_id"),
                    "lines": lyr.display_lines(lyr.parse_lrc(found["lrc"]), duration)}
        return {"kind": "plain", "lrclib_id": found.get("lrclib_id"), "lines": lyr.plain_lines(found.get("text") or "")}

    @staticmethod
    def separate(audio: Path, d: Path, model: str | None = None) -> None:
        py = smconfig.deployment().host_path("karaoke_python")
        if not py or not Path(py).exists():
            raise SourceError("The karaoke tools aren't installed on this machine (deployment host.karaoke_python).")
        p = pace.run([str(py), str(SEPARATE), "--in", str(audio), "--out-dir", str(d)] + (["--model", model] if model else []),
                     text=True, timeout=1800)
        last = (p.stdout or "").strip().splitlines()[-1:] or [""]
        try:
            res = json.loads(last[0])
        except ValueError:
            res = {"ok": False, "error": ((p.stderr or "").strip().splitlines() or ["no output"])[-1][:300]}
        if p.returncode != 0 or not res.get("ok"):
            raise SourceError(f"Removing the vocal failed: {res.get('error')}")
        info(f"karaoke: separated in {res.get('seconds')} s")

    def check_lead(self, sid: str, d: Path, source: Path) -> None:
        """The lead vocal stem near silent while the backing is loud (QUIET_VOCAL_*): the karaoke model kept the singing
        as backing vocals (two equal voices), so the backing track still has it. Separate again with every voice
        out (ALL_VOCALS_MODEL); the m4a stems are made again from the new ones. Once per song (song "separation")."""
        with self.store.lock:
            done = (self.store.s["songs"].get(sid) or {}).get("separation")
        voc, inst = d / "vocals.wav", d / "instrumental.wav"
        if done or not voc.is_file() or not inst.is_file() or not source.is_file():
            return
        v, i = mean_db(voc), mean_db(inst)
        if v > QUIET_VOCAL_DB and i - v < QUIET_VOCAL_GAP_DB:
            self.store.update_song(sid, separation="lead")
            return
        info(f"karaoke: {sid} lead vocal near silent ({v:.0f} dB, backing {i:.0f} dB): taking every voice out")
        self.step(sid, "separating", "taking every voice out")
        self.separate(source, d, ALL_VOCALS_MODEL)
        for stale in ("instrumental.m4a", "vocals.m4a", "sung.json"):   # made from the old stems: again
            (d / stale).unlink(missing_ok=True)
        self.store.update_song(sid, separation="all")

    @staticmethod
    def encode(wav: Path, out: Path) -> None:
        tmp = out.with_name(out.stem + ".tmp" + out.suffix)  # aside, then named (a cut-short one never counts)
        # on the karaoke batch cores, niced (soak test 4 Dec: three of these at 64-136% CPU on any core beside the
        # renderers while songs were prepared; pace.batch_cmd)
        subprocess.run(pace.batch_cmd(["ffmpeg", "-v", "error", "-y", "-i", str(wav), "-c:a", "aac", "-b:a", "192k",
                                       "-movflags", "+faststart", str(tmp)], nice=10),
                       check=True, capture_output=True, timeout=300)
        tmp.replace(out)
