"""The song loopback's calibration check (docs/KARAOKE.md "Lights follow the song"; owner, 1 Dec: "any loop back ...
should of course properly account for latency for the selected output devices ... your testing should include a
calibration step"): does the show hear the karaoke song when the ROOM does?

    .venv/bin/python -m tools.karaoke.evals.loopback_check [--secs 30] [--json out.json] [--record]

With Karaoke's "Lights follow: The song itself" on and a song playing, the show hears the song's own audio at the
position the room should be hearing, by the selected output's stored delay (show_service/song_loop.py). This listens
to both at once, sample for sample, on show_service's own clock (its levels feed, ?pcm=1: the loopback under its
stream name, the room mic as ever) and times one against the other (smsound.align: GCC-PHAT) in WIN_S windows, added
up (one delay: the peak adds, the noise doesn't; a quiet room's window alone is often just under sure):

    lag > 0   the room hears the song that much AFTER the lights' feed has it: the output's delay is stored too short
    lag < 0   the room hears it BEFORE: stored too long

The song's clock (the player's: the lyrics and the loopback both follow it) is read twice a second while listening.
A Sonos's clock is anchored on its position reads and is moved again whenever they say so (routes/karaoke/sonos_out.py):
the loopback jumps with it, the room doesn't, so the stretches either side of a move are judged apart and the move is
said. It also says where each of the two has the song against that clock (the song's own audio decoded): the
loopback within a ms of it means the loopback is right and the output's clock is off the room, the lyrics by the
same (2 Dec, a Sonos at volume 8: the loopback on the clock to 0.1 ms in every run; the room -12 to +8 ms off it
under most anchors, ~-48 ms under one re-anchored on two position reads, ~-120 ms under one re-anchored on a single
read that moved the clock -186 ms).

It only LISTENS: it plays, pauses and changes nothing (GETs and the levels WebSocket), so it can run beside a party.
It needs the song audible to the room mic, however quietly (the correlation finds it well under the room's noise;
"can't tell" when it doesn't), and the room mic on (it is, while a karaoke song plays).

--record (the calibration step): when sure (MIN_WINDOWS windows whose sum is sure and at least half of which find the
same delay within SPREAD_MS) and the clock didn't move, the lag is added to the selected output's stored delay, so the
loopback, the lyrics and the beat grid all move onto the room: a screen's or a device's ``trim_ms``
(smsound.latency.set_trim; taken from the next read, within a second), a Sonos zone's ``rel_heard_ms`` (taken at its
next Play, Seek or resume: the anchor). Run it again after to see ~0. Without --record nothing is written.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path
from typing import Any, Optional

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from smsound import align  # noqa: E402

FS = 8000                # the rate the correlation runs at
WIN_S = 5.0              # one window (the room mic's music at -60 dBFS: a window alone is often just under SURE)
MIN_WINDOWS = 3          # a stretch needs this many windows (15 s) to be judged
MAX_LAG_S = 1.0
OK_MS = 30.0             # within this the lamps' own response (80-180 ms rise) hides it: "in time"
SURE_N = 2               # windows that must find the stretch's delay on their own
SPREAD_MS = 15.0         # ... within this of it (the room's first reflection is ~9 ms behind the direct sound: a
                         # quiet window's peak may be either)
MOVE_MS = 5.0            # the song's clock moved more than this while listening: the stretches either side apart
MOVE_PAD_S = 1.5         # ... and this long after a move is left out (show_service reads Flask once a second)
RECORD_MAX_MS = 500.0    # a lag past this is not a calibration error (another fault): never recorded
LOOP_STREAM = "song-loopback"   # show_service.song_loop.SONG_STREAM


def _stretch(rows: list, curves: list, sr: int) -> dict:
    """One stretch of windows under one clock: their curves added up (one delay, so the peak adds and the noise
    doesn't), and how many windows find that delay on their own."""
    if len(curves) < MIN_WINDOWS:
        return {"windows": len(rows), "sure": False, "lag_ms": None, "score": None, "agree": 0, "spread_ms": None}
    s, score = align.peak(np.sum(curves, axis=0), sr)
    lag_ms = round(s * 1000.0, 1)
    near = [r["lag_ms"] for r in rows if r["lag_ms"] is not None and abs(r["lag_ms"] - lag_ms) <= SPREAD_MS]
    sure = score >= align.SURE and len(near) >= max(SURE_N, (len(rows) + 1) // 2)
    return {"windows": len(rows), "sure": sure, "lag_ms": lag_ms, "score": round(score, 1), "agree": len(near),
            "spread_ms": round(max(near) - min(near), 1) if near else None}


def judge(loop: np.ndarray, mic: np.ndarray, sr: int = FS, win_s: float = WIN_S, max_lag_s: float = MAX_LAG_S,
          skip: Any = ()) -> dict:
    """The lag of ``mic`` (what the room hears) behind ``loop`` (what the show hears), both from the same moment at
    ``sr``. ``skip``: sample ranges [a, b) to leave out, where the song's clock moved (the loopback jumps with it and
    the room doesn't): the stretches either side are judged apart, the verdict is the longest's. Per window (WIN_S,
    ``windows``) and per stretch; ``sure``: the stretch's added-up correlation is sure and at least half its windows
    find the same delay (within SPREAD_MS); then ``lag_ms`` is that delay and ``ok`` says whether it is within
    OK_MS. ``moved``: the clock moved while listening."""
    n = min(len(loop), len(mic))
    w = int(round(win_s * sr))
    skip = sorted((max(0, int(a)), min(n, int(b))) for a, b in skip if b > 0 and a < n)
    spans, at = [], 0
    for a, b in skip:
        if a > at:
            spans.append((at, a))
        at = max(at, b)
    if at < n:
        spans.append((at, n))
    rows, stretches = [], []
    for j, (a, b) in enumerate(spans):
        mine, curves = [], []
        for i in range(a, b - w + 1, w):
            c = align.curve(loop[i:i + w], mic[i:i + w], sr, max_lag_s)
            s, score = align.peak(c, sr) if c is not None else (None, 0.0)
            r = {"at_s": round(i / sr, 1), "stretch": j, "lag_ms": None if s is None else round(s * 1000.0, 1),
                 "score": round(score, 1), "sure": score >= align.SURE}
            mine.append(r)
            if c is not None:
                curves.append(c)
        rows += mine
        stretches.append({"from_s": round(a / sr, 1), "to_s": round(b / sr, 1), **_stretch(mine, curves, sr)})
    best = max(stretches, key=lambda x: (x["sure"], x["windows"]), default=None)
    sure = bool(best and best["sure"])
    lag_ms = best["lag_ms"] if sure else None
    return {"windows": rows, "stretches": stretches, "moved": bool(skip), "sure": sure, "lag_ms": lag_ms,
            "score": best["score"] if best else None, "spread_ms": best["spread_ms"] if sure else None,
            "ok": bool(sure and abs(lag_ms) <= OK_MS)}


def clock_moves(reads: list, t1: float, t2: float) -> tuple[list, list]:
    """The song's clock while listening, from Flask's player reads [(wall time, player)]: (its moves [(wall time,
    ms: + = the song now further on)], the wall-time ranges to leave out after each). The clock: where the song
    started on the wall clock (``at - pos_s``), the same for the lyrics and the loopback while it plays."""
    moves, out, last = [], [], None
    for tw, p in reads:
        try:
            t0 = float(p["at"]) - float(p["pos_s"])
        except (KeyError, TypeError, ValueError):
            continue
        if last is not None and abs(t0 - last[1]) * 1000.0 > MOVE_MS and t1 - MOVE_PAD_S <= tw <= t2 + MOVE_PAD_S:
            moves.append((tw, round((last[1] - t0) * 1000.0, 1)))
            out.append((last[0], tw + MOVE_PAD_S))
        last = (tw, t0)
    return moves, out


def against_clock(tape: np.ndarray, song: np.ndarray, t1: float, reads: list, delay_s: float, skip: list,
                  sr: int = FS, win_s: float = WIN_S) -> Optional[dict]:
    """Where ``tape`` (wall t1 on, at ``sr``) has the song against the player's clock: the lag (+ = later than the
    clock says the room hears it) of each window's samples behind the song's own audio (``song``, at ``sr``) at
    that clock's position, added up. ``skip``: the clock's moves (sample ranges, as judge)."""
    w = int(round(win_s * sr))
    curves = []
    for i in range(0, len(tape) - w + 1, w):
        if any(a < i + w and b > i for a, b in skip):
            continue
        tw = t1 + i / sr
        p = None
        for t, q in reads:                                # the clock in force at the window's start
            if t <= tw:
                p = q
        if p is None or p.get("state") != "playing":
            continue
        pos = float(p["pos_s"]) + (tw - float(p["at"])) - delay_s
        j = int(round(pos * sr))
        if j < 0 or j + w > len(song):
            continue
        c = align.curve(song[j:j + w], tape[i:i + w], sr, 0.5)
        if c is not None:
            curves.append(c)
    if len(curves) < MIN_WINDOWS:
        return None
    s, score = align.peak(np.sum(curves, axis=0), sr)
    return {"lag_ms": round(s * 1000.0, 1), "score": round(score, 1), "sure": score >= align.SURE}


def song_audio(sid: str, guide: float, sr: int = FS) -> Optional[np.ndarray]:
    """The song as the room's mix (the backing track + the lead vocal at the Voice level) at ``sr``, or None."""
    import subprocess
    import smconfig
    d = smconfig.state("karaoke", "songs", sid)
    out = None
    for name, g in (("instrumental.m4a", 1.0), ("vocals.m4a", guide)):
        if not (d / name).is_file() or g <= 0.0:
            continue
        try:
            b = subprocess.run(["nice", "-n", "19", "ffmpeg", "-nostdin", "-v", "error", "-threads", "1", "-i",
                                str(d / name), "-f", "s16le", "-ac", "1", "-ar", str(sr), "-"],
                               capture_output=True, timeout=120).stdout
        except (OSError, subprocess.SubprocessError):
            return None
        x = np.frombuffer(b, "<i2").astype(np.float32) * (g / 32768.0)
        out = x if out is None else out[:len(x)] + x[:len(out)]
    return out


def record(oid: str, lag_ms: float) -> dict:
    """The calibration step: ``lag_ms`` added to the output's stored delay (module docstring). ValueError for an
    output without one (none) or a lag that isn't a calibration error."""
    from smsound import latency as L
    from smsound import outputs as O
    if abs(lag_ms) > RECORD_MAX_MS:
        raise ValueError(f"{lag_ms:+.0f} ms is not a calibration error")
    kind = O.kind(oid)
    if kind == "sonos":
        old = L.sound(oid).get("rel_heard_ms")
        from routes.karaoke.sonos_out import HEARD_MS_DEFAULT
        old = float(old) if isinstance(old, (int, float)) else HEARD_MS_DEFAULT
        new = round(old + lag_ms, 1)
        L._update(oid, lambda snd: {**snd, "rel_heard_ms": new,
                                    "rel_heard_note": f"loopback_check {time.strftime('%d %b %H:%M')}: {lag_ms:+.0f} ms on {old:g}"})
        return {"output": oid, "field": "rel_heard_ms", "was": old, "now": new}
    if kind in ("screen", "device"):
        old = float(L.sound(oid).get("trim_ms") or 0.0)
        new = round(old + lag_ms, 1)
        L.set_trim(oid, new)
        return {"output": oid, "field": "trim_ms", "was": old, "now": float(L.sound(oid).get("trim_ms") or 0.0)}
    raise ValueError(f"{oid}: no delay to calibrate")


def _get(url: str) -> Any:
    import urllib.request
    try:
        with urllib.request.urlopen(url, timeout=3) as r:   # noqa: S310 - our own services
            return json.loads(r.read())
    except Exception:  # noqa: BLE001
        return None


def ready(now: Any, state: Any) -> Optional[str]:
    """Why the check can't run now (plain words), or None."""
    if not isinstance(now, dict):
        return "Flask doesn't answer (/api/songs/now)."
    if not isinstance(state, dict):
        return "show_service doesn't answer (/api/v1/state)."
    st, p = now.get("settings") or {}, now.get("player") or {}
    if st.get("lights_follow") != "song":
        return "Karaoke › Settings › Lights follow is on \"The room (mic)\": set it to \"The song itself\"."
    if now.get("source") != "karaoke" or p.get("state") != "playing":
        return "No karaoke song is playing: play one (any volume the room mic can hear)."
    lp = state.get("song_loop")
    if not isinstance(lp, dict):
        return "This show_service has no song loopback (restart it: scripts/ctl restart show)."
    if not lp.get("on_air"):
        return f"The loopback isn't on air yet (its audio: ready {lp.get('ready')}, loading {lp.get('loading')})."
    return None


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--secs", type=float, default=30.0, help="how long to listen")
    ap.add_argument("--json", help="write the result here")
    ap.add_argument("--record", action="store_true", help="add a sure lag to the output's stored delay")
    a = ap.parse_args()
    import smconfig
    from tools.karaoke.evals.sonos_e2e import MicTape
    flask, show = smconfig.url("flask").rstrip("/"), smconfig.url("show").rstrip("/")
    now, state = _get(f"{flask}/api/songs/now"), _get(f"{show}/api/v1/state")
    why = ready(now, state)
    if why:
        print(f"can't check: {why}")
        return 2
    st = now["settings"]
    oid = str(st.get("output"))
    sid = now["player"]["song_id"]
    feats = state.get("features") or {}
    print(f"song {sid} on {oid} (delay to the room {st.get('audio_delay_ms')} ms"
          + ("; a Sonos's clock is anchored to the room" if oid.startswith("sonos:") else "") + ")")
    print(f"the show hears: {feats.get('stream')} · gate {feats.get('gate')} · {feats.get('lufs_s')} LUFS")
    loop, mic = MicTape(LOOP_STREAM).start(), MicTape(None).start()
    reads: list = []
    t_end = time.time() + a.secs + 2.0
    while time.time() < t_end:
        time.sleep(0.5)
        n2 = _get(f"{flask}/api/songs/now") or {}
        p2 = n2.get("player") or {}
        if p2.get("state") != "playing" or p2.get("song_id") != sid:
            print("the song stopped, paused or changed while listening: run it again")
            return 2
        reads.append((time.time(), p2))
    t2 = time.time() - 0.7
    t1 = t2 - a.secs
    x, y = loop.window(t1, t2, FS), mic.window(t1, t2, FS)
    loop.stop.set()
    mic.stop.set()
    if x is None or y is None:
        print("can't check: " + ("the loopback's samples didn't come (levels ?stream=song-loopback)" if x is None
                                 else "the room mic's samples didn't come (is the mic on?)"))
        return 2
    moves, out_t = clock_moves(reads, t1, t2)
    skip = [(int((ta - t1) * FS), int((tb - t1) * FS)) for ta, tb in out_t]
    out = judge(x, y, skip=skip)
    out.update(output=oid, song=sid, secs=a.secs, clock_moves=[{"at": round(t - t1, 1), "ms": ms} for t, ms in moves],
               mic_db=mic.level_db(t1, t2), loop_db=loop.level_db(t1, t2),
               mic_coverage=round(mic.coverage(t1, t2), 3), loop_coverage=round(loop.coverage(t1, t2), 3))
    print(f"room mic {out['mic_db']} dBFS (heard {out['mic_coverage']:.0%}), loopback {out['loop_db']} dBFS "
          f"(heard {out['loop_coverage']:.0%})")
    for t, ms in moves:
        print(f"  the song's clock moved {ms:+.0f} ms at {t - t1:.1f} s (the player re-anchored: the lyrics and the "
              f"loopback move with it, the room doesn't): judged either side apart")
    for r in out["windows"]:
        lag = "   none" if r["lag_ms"] is None else f"{r['lag_ms']:+7.1f}"
        print(f"  {r['at_s']:5.1f} s: {lag} ms   score {r['score']:5.1f}{'' if r['sure'] else '   (alone: not sure)'}")
    for k in out["stretches"]:
        if k["lag_ms"] is not None:
            print(f"  {k['from_s']:.0f}-{k['to_s']:.0f} s together: {k['lag_ms']:+.1f} ms, score {k['score']}, "
                  f"{k['agree']} of {k['windows']} windows agree{'' if k['sure'] else ' (not sure)'}")
    # The two halves of the lag: where each has the song against the player's clock (what the lyrics follow)
    try:
        delay_s = float(st.get("audio_delay_ms") or 0.0) / 1000.0
        song = song_audio(sid, float(st.get("guide") or 0.0))
    except Exception:  # noqa: BLE001 - only an explanation
        song = None
    if song is not None:
        out["loop_vs_clock"] = against_clock(x, song, t1, reads, delay_s, skip)
        out["room_vs_clock"] = against_clock(y, song, t1, reads, delay_s, skip)
        for name, k in (("the loopback", "loop_vs_clock"), ("the room", "room_vs_clock")):
            v = out[k]
            if v is not None:
                print(f"  {name} vs the song's clock (the lyrics'): {v['lag_ms']:+.1f} ms (score {v['score']}"
                      f"{'' if v['sure'] else ', not sure'})")
    if not out["sure"]:
        print("can't tell: the windows don't agree on one delay (the room mic hears too little of the song: turn it "
              "up a little" + ("; or the song's clock moved: run it again" if moves else "") + "). Nothing changed.")
    else:
        lag = out["lag_ms"]
        how = "in time" if out["ok"] else ("the room hears it LATER than the lights' feed" if lag > 0
                                           else "the room hears it EARLIER than the lights' feed")
        print(f"loopback vs the room: {lag:+.1f} ms ({how}; within ±{OK_MS:.0f} ms is in time)")
        lc = out.get("loop_vs_clock")
        if not out["ok"] and lc and lc["sure"] and abs(lc["lag_ms"]) <= 2.0:
            print("  the loopback is on the song's clock: the room hears the output off that clock, so the lyrics are "
                  "off by the same (the output's delay, or a Sonos's anchor)")
        if a.record:
            if moves:
                print("not recorded: the song's clock moved while listening (a stored delay can't be judged from it)")
            else:
                try:
                    out["recorded"] = record(oid, lag)
                    r = out["recorded"]
                    print(f"recorded: {oid} {r['field']} {r['was']:g} -> {r['now']:g} ms"
                          + (" (taken at the Sonos's next Play, Seek or resume)" if r["field"] == "rel_heard_ms" else ""))
                except ValueError as e:
                    print(f"not recorded: {e}")
        elif not out["ok"]:
            print("run it again with --record to add that to the output's stored delay (the calibration step)")
    if a.json:
        Path(a.json).write_text(json.dumps(out, indent=1))
    return 0 if out["sure"] and (out["ok"] or a.record) else 1


if __name__ == "__main__":
    import smconfig.devices
    smconfig.devices.real("loopback_check")          # it listens to the running show (smconfig/devices.py)
    sys.exit(main())
