#!/usr/bin/env python3
"""Fetch a recorded session from the drawing-room sender and make its files (owner, 2 Dec: "record session should be
both mp4 of live audio AND midi"; the whole evening, kept for later: debugging, pulling apart into MIDI tracks).

The sender (tools/show_sender, the Tape class) records the room mic and the piano's MIDI to its own disk while
show_service's SUBSCRIBE says so (show_service/session_tape.py). This pulls ~/show-sender/sessions/<id>/ from it over
ssh (the deployment's ``kiosk`` host and user, smconfig) and writes, under --out/<id>/:
  <id>.m4a        the room's audio, AAC in an MP4 container, from the session's start: each captured stretch at its
                  capture time, silence where the mic was off or dropped (so it lines up with the MIDI throughout)
  <id>.mid        the piano, SMF type 0, 960 PPQ at 120 bpm (1920 ticks a second), from the same start, every event
                  as the piano sent it (all channels; note-offs, pedals)
  session.json    the sender's own record, plus {"made": {...}} saying what was made
  raw/            the sender's files as they came (midi.jsonl, audio-*.pcm): nothing is thrown away
It also puts the .mid in the piano recordings folder (--recordings) as "Session <date>", so the app's Recordings,
Play it and Score have it. Safe to run again (it re-pulls and remakes). Exit 0 with a JSON summary on stdout.

    ~/.venvs/sm-show/bin/python tools/session_tape/fetch.py --id 20261204-190000 [--host user@host]
"""

from __future__ import annotations

import argparse
import datetime
import json
import pathlib
import secrets
import shutil
import subprocess
import sys

REPO = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))

OUT = pathlib.Path.home() / ".local" / "share" / "screen-machine" / "sessions"
RECORDINGS = pathlib.Path.home() / ".local" / "share" / "screen-machine" / "piano-recordings"
PPQ, TEMPO_US = 960, 500_000
TICKS_PER_S = PPQ * 1_000_000.0 / TEMPO_US
CHUNK = 1 << 20


def kiosk_host() -> str:
    import smconfig
    k = smconfig.deployment().kiosk or {}
    host, user = k.get("host"), k.get("user")
    if not host:
        raise SystemExit("no kiosk host in the deployment (deployment.yaml kiosk.host)")
    return f"{user}@{host}" if user else str(host)


def pull(host: str, rid: str, raw: pathlib.Path) -> None:
    raw.mkdir(parents=True, exist_ok=True)
    cmd = ["rsync", "-a", "-e", "ssh -o BatchMode=yes -o ConnectTimeout=10", f"{host}:show-sender/sessions/{rid}/",
           f"{raw}/"]
    if shutil.which("rsync") is None:
        cmd = ["scp", "-q", "-o", "BatchMode=yes", "-r", f"{host}:show-sender/sessions/{rid}/.", str(raw)]
    subprocess.run(cmd, check=True, timeout=3600)


def make_audio(meta: dict, raw: pathlib.Path, dest: pathlib.Path, t0: int) -> dict:
    """The segments on one timeline from t0 (ns), silence between, through ffmpeg to AAC (.m4a)."""
    segs = sorted((g for g in meta.get("segments") or [] if g.get("samples")), key=lambda g: g["t_ns"])
    if not segs:
        return {"audio": None, "why": "no audio was recorded (the mic was off or muted all session)"}
    rate, ch = int(segs[0]["rate"]), int(segs[0]["channels"])
    frame = 2 * ch
    proc = subprocess.Popen(["ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error", "-y", "-f", "s16le",
                             "-ar", str(rate), "-ac", str(ch), "-i", "-", "-c:a", "aac", "-b:a", "160k",
                             "-movflags", "+faststart", str(dest)], stdin=subprocess.PIPE)
    pos = 0                                                    # samples written
    gaps = 0.0
    try:
        for g in segs:
            if int(g["rate"]) != rate or int(g["channels"]) != ch:
                continue                                       # a different format (never in practice): left out
            start = max(0, round((g["t_ns"] - t0) * rate / 1e9))
            if start > pos:
                gaps += (start - pos) / rate
                left = start - pos
                while left > 0:
                    n = min(left, CHUNK)
                    proc.stdin.write(b"\0" * (n * frame))
                    left -= n
                pos = start
            skip = (pos - start) * frame                       # an overlap (clock jitter): drop what is already in
            path = raw / g["file"]
            if not path.exists():
                continue
            with path.open("rb") as f:
                if skip:
                    f.seek(skip)
                while buf := f.read(CHUNK * frame):
                    buf = buf[: len(buf) - len(buf) % frame]
                    proc.stdin.write(buf)
                    pos += len(buf) // frame
        proc.stdin.close()
        code = proc.wait(timeout=3600)
    except BrokenPipeError:
        code = proc.wait()
    if code != 0:
        raise RuntimeError(f"ffmpeg failed ({code})")
    return {"audio": dest.name, "audio_s": round(pos / rate, 1), "silence_s": round(gaps, 1), "rate": rate}


def make_midi(raw: pathlib.Path, dest: pathlib.Path, t0: int, title: str) -> dict:
    import mido
    events = []
    path = raw / "midi.jsonl"
    if path.exists():
        for line in path.read_text().splitlines():
            try:
                o = json.loads(line)
                t, (st, d1, d2) = int(o["t"]), o["m"]
            except (ValueError, KeyError, TypeError):
                continue                                       # a line cut by a crash: the rest stands
            events.append((t, int(st), int(d1), int(d2)))
    events.sort(key=lambda e: e[0])
    notes = sum(1 for _t, st, _a, v in events if st & 0xF0 == 0x90 and v > 0)
    if not events:
        return {"midi": None, "notes": 0, "why": "no MIDI came from the piano this session"}
    mf = mido.MidiFile(type=0, ticks_per_beat=PPQ)
    tr = mido.MidiTrack()
    mf.tracks.append(tr)
    tr.append(mido.MetaMessage("track_name", name=title, time=0))
    tr.append(mido.MetaMessage("set_tempo", tempo=TEMPO_US, time=0))
    last = 0
    for t, st, d1, d2 in events:
        tick = max(0, round((t - t0) / 1e9 * TICKS_PER_S))
        try:
            msg = mido.Message.from_bytes([st, d1, d2])
        except ValueError:
            continue
        msg.time = max(0, tick - last)
        last = max(last, tick)
        tr.append(msg)
    tr.append(mido.MetaMessage("end_of_track", time=round(TICKS_PER_S)))
    mf.save(str(dest))
    return {"midi": dest.name, "notes": notes, "events": len(events),
            "midi_s": round((events[-1][0] - t0) / 1e9, 1)}


def to_recordings(mid: pathlib.Path, meta: dict, made: dict, folder: pathlib.Path, title: str) -> str:
    """The .mid as a piano recording (recorder.py's folder and JSON), so the app lists it."""
    wall = meta["started_wall_ns"] / 1e9
    stamp = datetime.datetime.fromtimestamp(wall)
    rid = f"{stamp:%Y%m%d-%H%M%S}-{secrets.token_hex(2)}"
    folder.mkdir(parents=True, exist_ok=True)
    for old in folder.glob("*.json"):                          # fetched before: replace that one, keep its id
        try:
            o = json.loads(old.read_text())
        except ValueError:
            continue
        if o.get("session") == meta["id"]:
            rid = o["id"]
    shutil.copyfile(mid, folder / f"{rid}.mid")
    row = {"v": 1, "id": rid, "title": title,
           "recorded_at": datetime.datetime.fromtimestamp(wall).astimezone().isoformat(timespec="seconds"),
           "duration_s": made.get("midi_s"), "notes": made.get("notes"), "events": made.get("events"),
           "wall_start": round(wall, 6), "stream": "room-piano", "ppq": PPQ, "bpm": 120,
           "session": meta["id"], "audio": made.get("audio")}
    tmp = folder / f"{rid}.json.tmp"
    tmp.write_text(json.dumps(row, indent=1))
    tmp.replace(folder / f"{rid}.json")
    return rid


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--id", required=True, help="the session id (show_service/session_tape.py)")
    ap.add_argument("--host", help="user@host of the sender (default: the deployment's kiosk)")
    ap.add_argument("--out", type=pathlib.Path, default=OUT)
    ap.add_argument("--recordings", type=pathlib.Path, default=RECORDINGS)
    ap.add_argument("--no-pull", action="store_true", help="use the raw/ folder already here")
    a = ap.parse_args(argv)
    if not all(c.isalnum() or c in "-_" for c in a.id):
        raise SystemExit("bad id")
    dest = a.out / a.id
    raw = dest / "raw"
    if not a.no_pull:
        pull(a.host or kiosk_host(), a.id, raw)
    meta = json.loads((raw / "session.json").read_text())
    t0 = int(meta["started_mono_ns"])
    when = datetime.datetime.fromtimestamp(meta["started_wall_ns"] / 1e9)
    title = f"Session {when:%a %d %b %H:%M}"
    made: dict = {"title": title}
    made.update(make_midi(raw, dest / f"{a.id}.mid", t0, title))
    made.update(make_audio(meta, raw, dest / f"{a.id}.m4a", t0))
    if made.get("midi"):
        made["recording"] = to_recordings(dest / f"{a.id}.mid", meta, made, a.recordings, title)
    made["at"] = datetime.datetime.now().astimezone().isoformat(timespec="seconds")
    (dest / "session.json").write_text(json.dumps({**meta, "made": made}, indent=1))
    print(json.dumps({"id": a.id, "dir": str(dest), **made}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
