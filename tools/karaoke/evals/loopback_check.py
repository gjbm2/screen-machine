"""The song loopback's calibration check (docs/KARAOKE.md "Lights follow the song"; owner, 1 Dec: "any loop back ...
should of course properly account for latency for the selected output devices ... your testing should include a
calibration step"): does the show hear the karaoke song when the ROOM does?

    .venv/bin/python -m tools.karaoke.evals.loopback_check [--secs 30] [--json out.json] [--record]

With Karaoke's "Lights follow: The song itself" on and a song playing, the show hears the song's own audio at the
position the room should be hearing, by the selected output's stored delay (show_service/song_loop.py). This listens
to both at once, sample for sample, on show_service's own clock (its levels feed, ?pcm=1: the loopback under its
stream name, the room mic as ever) and times one against the other (smsound.align: GCC-PHAT), in WINDOWS windows:

    lag > 0   the room hears the song that much AFTER the lights' feed has it: the output's delay is stored too short
    lag < 0   the room hears it BEFORE: stored too long

It only LISTENS: it plays, pauses and changes nothing (GETs and the levels WebSocket), so it can run beside a party.
It needs the song audible to the room mic, however quietly (the correlation finds it well under the room's noise;
"can't tell" when it doesn't), and the room mic on (it is, while a karaoke song plays).

--record (the calibration step): when the windows agree (at least SURE_N sure ones within SPREAD_MS), the median lag
is added to the selected output's stored delay, so the loopback, the lyrics and the beat grid all move onto the room:
a screen's or a device's ``trim_ms`` (smsound.latency.set_trim; taken from the next read, within a second), a Sonos
zone's ``rel_heard_ms`` (taken at its next Play, Seek or resume: the anchor). Run it again after to see ~0.
Without --record nothing is written.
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
WINDOWS = 3
MAX_LAG_S = 1.0
OK_MS = 40.0             # within this the lamps' own response (80-180 ms rise) hides it: "in time"
SURE_N = 2               # windows that must find the delay
SPREAD_MS = 15.0         # ... and agree this well
RECORD_MAX_MS = 500.0    # a lag past this is not a calibration error (another fault): never recorded
LOOP_STREAM = "song-loopback"   # show_service.song_loop.SONG_STREAM


def judge(loop: np.ndarray, mic: np.ndarray, sr: int = FS, windows: int = WINDOWS,
          max_lag_s: float = MAX_LAG_S) -> dict:
    """The lag of ``mic`` (what the room hears) behind ``loop`` (what the show hears), both from the same moment at
    ``sr``: per window and overall. ``sure``: enough windows found it and they agree; then ``lag_ms`` is their
    median and ``ok`` says whether it is within OK_MS."""
    n = min(len(loop), len(mic))
    step = n // max(1, windows)
    rows = []
    for i in range(windows):
        a, b = loop[i * step:(i + 1) * step], mic[i * step:(i + 1) * step]
        s, score = align.lag(a, b, sr, max_lag_s)
        rows.append({"lag_ms": round(s * 1000.0, 1), "score": round(score, 1), "sure": score >= align.SURE})
    good = [r["lag_ms"] for r in rows if r["sure"]]
    spread = (max(good) - min(good)) if good else None
    sure = len(good) >= min(SURE_N, windows) and spread is not None and spread <= SPREAD_MS
    lag_ms = round(float(np.median(good)), 1) if sure else None
    return {"windows": rows, "sure": sure, "lag_ms": lag_ms, "spread_ms": spread,
            "ok": bool(sure and abs(lag_ms) <= OK_MS)}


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
    feats = state.get("features") or {}
    print(f"song {now['player']['song_id']} on {oid} (delay to the room {st.get('audio_delay_ms')} ms"
          + ("; a Sonos's clock is anchored to the room" if oid.startswith("sonos:") else "") + ")")
    print(f"the show hears: {feats.get('stream')} · gate {feats.get('gate')} · {feats.get('lufs_s')} LUFS")
    loop, mic = MicTape(LOOP_STREAM).start(), MicTape(None).start()
    t_end = time.time() + a.secs + 2.0
    while time.time() < t_end:
        time.sleep(1.0)
        n2 = _get(f"{flask}/api/songs/now") or {}
        if (n2.get("player") or {}).get("state") != "playing":
            print("the song stopped or paused while listening: run it again")
            return 2
    t2 = time.time() - 0.7
    t1 = t2 - a.secs
    x, y = loop.window(t1, t2, FS), mic.window(t1, t2, FS)
    loop.stop.set()
    mic.stop.set()
    if x is None or y is None:
        print("can't check: " + ("the loopback's samples didn't come (levels ?stream=song-loopback)" if x is None
                                 else "the room mic's samples didn't come (is the mic on?)"))
        return 2
    out = judge(x, y)
    out.update(output=oid, song=now["player"]["song_id"], secs=a.secs,
               mic_db=mic.level_db(t1, t2), loop_db=loop.level_db(t1, t2),
               mic_coverage=round(mic.coverage(t1, t2), 3), loop_coverage=round(loop.coverage(t1, t2), 3))
    print(f"room mic {out['mic_db']} dBFS (heard {out['mic_coverage']:.0%}), loopback {out['loop_db']} dBFS "
          f"(heard {out['loop_coverage']:.0%})")
    for i, r in enumerate(out["windows"]):
        print(f"  window {i + 1}: {r['lag_ms']:+7.1f} ms   score {r['score']:5.1f}{'' if r['sure'] else '   (not sure)'}")
    if not out["sure"]:
        print("can't tell: the room mic doesn't hear enough of the song to time it (turn it up a little, or the "
              "windows disagree). Nothing changed.")
    else:
        lag = out["lag_ms"]
        how = "in time" if out["ok"] else ("the room hears it LATER than the lights' feed" if lag > 0
                                           else "the room hears it EARLIER than the lights' feed")
        print(f"loopback vs the room: {lag:+.1f} ms ({how}; within ±{OK_MS:.0f} ms is in time)")
        if a.record:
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
    sys.exit(main())
