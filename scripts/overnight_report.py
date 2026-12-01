#!/usr/bin/env python3
"""The overnight test run's report (scripts/overnight-e2e): one line per step, the karaoke soak in detail, the
failures with their own words. Written to <run dir>/report.txt; --email sends it through the app's alert channel
(utils/alerts/channels/email_gmail.py, to ALERT_EMAIL_TO).

    .venv/bin/python scripts/overnight_report.py ~/.cache/sm-overnight/<stamp> [--email]
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any, Optional

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

TITLES = {
    "karaoke_soak": "Karaoke under load (4 songs downloaded + prepared while singing, both TVs live)",
    "karaoke_sonos_e2e": "Karaoke on the Sonos: start, pause, resume, seek, voice, mute, stop, lyric sync by mic",
    "karaoke_room_e2e": "Karaoke in the room: mode, add, play, screens live, mic, lights, stop, back",
    "karaoke_sync_eval": "Karaoke TV page: lyrics vs sound (headless, fake clock, late replies)",
    "pytest_app": "App tests (Flask, scheduler, generator, karaoke, smconfig, lightmask)",
    "pytest_room_service": "room_service tests",
    "pytest_show_service": "show_service tests (+ art director eval checks)",
    "pytest_stream_service": "Renderer tests (no GPU)",
    "pytest_piano_render": "Virtual piano tests",
    "pytest_dot_service": "E-ink tag tests",
    "frontend_tests": "Frontend unit tests",
    "ctl_smoke": "scripts/ctl smoke test (fake services)",
    "smconfig_check": "Deployment config check",
    "check_generator": "Generator set-up check (RunPod endpoints, buckets)",
    "check_api": "Generation API end to end (one real picture)",
}


def tail(p: Path, n: int = 400) -> list[str]:
    try:
        return p.read_text(errors="replace").splitlines()[-n:]
    except OSError:
        return []


def digest(name: str, rc: int, log: Path, out: Path) -> tuple[bool, str, list[str]]:
    """(passed, one line, failure lines)."""
    lines = tail(log, 3000)
    fails: list[str] = []
    if rc == 124 or rc == 137:
        return False, "timed out", [l for l in lines[-5:]]
    if name.startswith("pytest_"):
        summ = next((l for l in reversed(lines) if re.search(r"\b(passed|failed|error)", l) and " in " in l), "")
        fails = [l for l in lines if l.startswith(("FAILED ", "ERROR "))][:15]
        return rc == 0, summ.strip("= ").strip() or f"exit {rc}", fails
    if name.startswith("karaoke_") and name != "karaoke_sync_eval":
        summ = next((l for l in reversed(lines) if "checks passed" in l), "")
        fails = [l.strip() for l in lines if l.strip().startswith("FAIL ")]
        fails = list(dict.fromkeys(fails))[:25]
        extra = [l.strip() for l in lines if l.startswith(("sync (ms", "room mic:"))]
        return rc == 0, (summ.strip() or f"exit {rc}") + ("; " + "; ".join(extra) if extra else ""), fails
    if name == "karaoke_sync_eval":
        try:
            c = json.loads((out / "karaoke_sync_eval.json").read_text())["clock"]
            lyr, srv = c.get("sound_minus_lyric_clock") or {}, c.get("sound_minus_server") or {}
            ok = rc == 0 and lyr and srv and lyr["p95|x|"] <= 0.05 and srv["p95|x|"] <= 0.3
            return bool(ok), (f"{c['frames']} frames; sound vs lyric clock p95 {lyr.get('p95|x|')} s (<= 0.05), "
                              f"vs server p95 {srv.get('p95|x|')} s (<= 0.3), {c.get('frames_without_sound')} frames "
                              f"without sound"), []
        except Exception as e:  # noqa: BLE001
            return False, f"no result ({e}); exit {rc}", lines[-8:]
    if name == "frontend_tests":
        get = lambda k: sum(int(l.split()[-1]) for l in lines if l.startswith(f"# {k} "))  # noqa: E731
        fails = [l.strip() for l in lines if l.lstrip().startswith("not ok ")][:15]
        return rc == 0, f"{get('pass')} passed, {get('fail')} failed", fails
    fails = [l.strip() for l in lines if re.match(r"\s*(FAIL|not ok|Traceback|Error)", l)][:15]
    last = next((l.strip() for l in reversed(lines) if l.strip()), "")
    return rc == 0, (last[:200] if rc == 0 else f"exit {rc}: {last[:200]}"), fails


def soak_detail(out: Path) -> list[str]:
    try:
        d = json.loads((out / "karaoke_soak.json").read_text())
    except Exception:  # noqa: BLE001
        return []
    s = d.get("summary") or {}
    L = ["", "KARAOKE UNDER LOAD, in detail",
         f"  room {s.get('room')}, screens {', '.join(s.get('screens') or [])}, Sonos {s.get('zone')} at volume "
         f"{s.get('volume')} (was {s.get('volume_before')}); room before the song {s.get('quiet_db')} dB"]
    for p in s.get("prep") or []:
        st = (s.get("prep_stages") or {}).get(p.get("title")) or {}
        L.append(f"  prepared: {p.get('artist')} - {p.get('title')}: {p.get('status')} in {p.get('prep_s')} s"
                 + (f" (stages first seen at: {', '.join(f'{k} {v}s' for k, v in st.items())})" if st else "")
                 + (f" ERROR {p.get('error')}" if p.get("error") else ""))
    for r in s.get("songs") or []:
        L.append(f"  sung: {r['title']} ({r['secs']} s, volume {r['volume']}): mic {r['mic_db']} dB "
                 f"(covers {r['mic_cover']:.0%}), clock rate {r['rate']}, {r['jumps']} jumps; live "
                 + ", ".join(f"{k} {v:.0%}" for k, v in (r.get("live") or {}).items()))
        for scr, rd in (r.get("render") or {}).items():
            if not rd:
                L.append(f"      {scr}: no live session")
                continue
            tv = rd.get("tv") or []
            L.append(f"      {scr}: {rd['fps']}/{rd['target_fps']} fps, {rd['late']} late ({rd['late_pct']}%), "
                     f"render p95 {rd['render_ms_p95']} ms, degrade max {rd['degrade_max']}; TV: "
                     + "; ".join(f"{c.get('role') or 'page'} {c['presented']} shown/{c['dropped']} dropped/"
                                 f"{c['stalls']} stalls" for c in tv))
    for k, label in (("flask_now_ms", "Flask /karaoke/now ms"), ("room_status_ms", "room_service /status ms"),
                     ("win_cpu", "Windows CPU (% Processor Performance = clock vs nominal)"), ("wsl_load", "WSL load"),
                     ("udp", "kernel UDP"), ("mic_lost_s", "mic seconds lost"), ("gpu", "GPU (desktop card)")):
        if s.get(k) is not None:
            v = s[k]
            if isinstance(v, dict):
                v = {kk: vv for kk, vv in v.items() if kk != "idle_before"}
            L.append(f"  {label}: {json.dumps(v)}")
    return L


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("--email", action="store_true")
    a = ap.parse_args()
    out = Path(a.out).expanduser()
    res = [json.loads(l) for l in (out / "results.jsonl").read_text().splitlines() if l.strip()]
    head = (out / "head").read_text().strip() if (out / "head").exists() else "?"
    rows, bad = [], []
    for r in res:
        ok, line, fails = digest(r["name"], r["rc"], Path(r["log"]), out)
        rows.append((r, ok, line, fails))
        if not ok:
            bad.append(r["name"])
    room = [x for x in rows if x[0]["name"] in ("karaoke_soak", "karaoke_sonos_e2e", "karaoke_room_e2e")]
    L = [f"Overnight tests, {out.name} (code at {head}): "
         + ("ALL PASSED" if not bad else f"{len(bad)} of {len(rows)} steps failed: {', '.join(bad)}"),
         f"Logs: {out}", ""]
    if not room:
        L.append("(the room tests didn't run)")
    for r, ok, line, _ in rows:
        L.append(f"{'PASS' if ok else 'FAIL'}  {TITLES.get(r['name'], r['name'])} [{r['secs']} s]: {line}")
    L += soak_detail(out)
    if bad:
        L += ["", "FAILURES"]
        for r, ok, line, fails in rows:
            if not ok:
                L.append(f"{r['name']} (log {r['log']}):")
                L += [f"    {f[:300]}" for f in fails] or ["    (see the log)"]
    text = "\n".join(L) + "\n"
    (out / "report.txt").write_text(text)
    print(text)
    if a.email:
        from dotenv import load_dotenv
        load_dotenv(ROOT / ".env")
        from utils.alerts.channels.email_gmail import GmailChannel
        subj = ("[screen-machine] Overnight tests: all passed" if not bad
                else f"[screen-machine] Overnight tests: {len(bad)} of {len(rows)} failed")
        ok = GmailChannel().send(subj, text)
        print(f"email: {'sent' if ok else 'FAILED'}")
        return 0 if ok else 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
