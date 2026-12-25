#!/usr/bin/env python3
"""The HDR kiosk's frame drops: tries the likely mends on the north TV, one after another, and always ends on kiosk.service.

  sudo python3 ~/kiosk-hdr/trial/tv_trial.py                  the whole list, about 9 minutes, both TVs restart each time
  sudo python3 ~/kiosk-hdr/trial/tv_trial.py off mended       only these
  sudo python3 ~/kiosk-hdr/trial/tv_trial.py --back           stop it and go back to kiosk.service now

It runs on as a unit of its own (kiosk-hdr-trial), so a lost connection doesn't matter; the results are in trial/result.txt.
A second unit (kiosk-hdr-trial-safety) goes back to kiosk.service if this one dies. Changes nothing for good: options go in
/run, and the EDID of the 10-bit try is taken away again. It doesn't start if it would run into the 04:30 browser cycle, or
while a TV is live (--force)."""
import glob, os, pwd, re, signal, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import measure as M
from edid_420 import only_420

P, ENV, STATE, OUT = "/opt/kiosk-hdr", "/run/kiosk-hdr-trial.env", "/run/kiosk-hdr-trial.edid", f"{HERE}/result.txt"
CLIPS, PORT, CONN = f"{HERE}/../clips", 8099, "/sys/class/drm/card1-HDMI-A-1"
DEBUG = "/sys/module/drm/parameters/debug"
ON = "KIOSK_HDR_NORTH=on KIOSK_HDR_SOUTH=off "
SHIPPED = ON + "KIOSK_HIDE_F16=0 KIOSK_HIDE_CCS=0 KIOSK_TELL_ALL=1"
TRIES = {   # name: (options, what it is)
    "old": (None, "today's kiosk, untouched"),
    "off": ("KIOSK_HDR_NORTH=off KIOSK_HDR_SOUTH=off", "new stack, HDR off (the control)"),
    "shipped": (SHIPPED, "HDR on north, as in the first try"),
    "mended": (ON, "HDR on north, Chrome draws plain 10 bit, south not told about HDR"),
    "mended-420": (ON, "the same, and 4K60 as 4:2:0 so that 10 bit fits the cable"),
    "half-float": (ON + "KIOSK_HIDE_F16=0", "HDR on north, Chrome draws plain half float"),
    "copy": (ON + "KIOSK_VIDEO=copy", "as mended, Chrome's other video path"),
}
ORDER = "old off shipped mended shipped mended mended-420 copy".split()


def sh(*a): return subprocess.run(a, capture_output=True, text=True).stdout.strip()
def active(u): return sh("systemctl", "is-active", u) in ("active", "activating")
def write(path, data):
    with open(path, "wb", buffering=0) as f: f.write(data)
def say(*a):
    line = " ".join(map(str, a)); print(line, flush=True)
    with open(OUT, "a") as f: f.write(line + "\n")
def quiet(f, *a, default=None):
    try: return f(*a)
    except Exception: return default


def debugfs():
    return next(iter(glob.glob("/sys/kernel/debug/dri/*/HDMI-A-1/edid_override")), "")[:-len("/HDMI-A-1/edid_override")]


def edid(on):
    """Only while neither kiosk is drawing: north's EDID with 4K60 in 4:2:0 only, or its own again."""
    f = f"{debugfs()}/HDMI-A-1/edid_override"
    if on:
        new = only_420(open(f"{CONN}/edid", "rb").read()); open(STATE, "w").close(); write(f, new)
    else:
        write(f, b"reset"); quiet(os.remove, STATE)
    write(f"{CONN}/status", b"detect"); time.sleep(1)
    return not on or open(f"{CONN}/edid", "rb").read() == new


def ready(new, secs):
    """Both TVs' Chromes answer with a loaded page, and are the new stack's, or the old one's."""
    mine = re.search(r"Google Chrome (\S+)", open(f"{P}/VERSIONS").read())[1]
    end = time.time() + secs
    while time.time() < end:
        def ok(port):
            import urllib.request
            v = urllib.request.urlopen(f"http://127.0.0.1:{port}/json/version", timeout=2).read().decode()
            return (f"Chrome/{mine}" in v) == new and M.js(port, "document.readyState", 3) == "complete"
        if quiet(ok, 9222) and quiet(ok, 9223): return True
        time.sleep(1)
    return False


def back():
    """Everything as it was: options gone, EDID its own, kiosk.service on the TVs."""
    quiet(os.remove, ENV); quiet(write, DEBUG, b"0")
    if os.path.exists(STATE):
        sh("systemctl", "stop", "kiosk-hdr.service"); quiet(edid, False)
    sh("systemctl", "start", "kiosk.service")
    good = ready(False, 60)
    if not good:
        sh("systemctl", "restart", "kiosk.service"); good = ready(False, 60)
    quiet(lambda: M.js(9222, M.STOP_JS))
    say(f"{time.strftime('%T')} back on kiosk.service: {sh('systemctl', 'is-active', 'kiosk.service')}, both pages up: {good}")


def signal_out(since):
    """What the driver sends to each TV: from its state dump at the mode set, and from its own list of what is showing now."""
    out = {}
    dump = sh("journalctl", "-k", "-o", "cat", f"--since=@{int(since)}")
    info = open(f"{debugfs()}/i915_display_info").read()
    for tv, conn in (("north", "HDMI-A-1"), ("south", "HDMI-A-2")):
        b = next((b for b in re.split(r"(?m)^(?=\[CRTC:)", info) if conn in b.split("Connector info")[0]), "")
        pipe = (re.search(r"pipe (\w)\]", b) or [0, "?"])[1]
        bpp, plane = re.search(r"bpp=(\d+)", b), re.search(r"type=PRI.*?\[FB:\d+\] (\S+) .*?,(0x[0-9a-f]+),(\d+x\d+)", b, re.S)
        last = [d for d in re.split(r"(?=\[CRTC:\d+:pipe \w\] enable: )", dump) if re.match(rf"\[CRTC:\d+:pipe {pipe}\] enable: yes", d)]
        get = lambda rx: (re.findall(rx, last[-1]) or ["?"])[0] if last else "?"
        out[tv] = (f"{get(r'output format: ([^,\s]+)')}, {int(bpp[1]) // 3 if bpp else '?'} bit, {get(r'port clock: (\d+)')} kHz; "
                   f"shows {f'{plane[1]} layout {plane[2]} {plane[3]}' if plane else '?'}")
        if tv == "north":
            with open(f"{HERE}/driver.log", "a") as f: f.write(f"\n===== {time.strftime('%F %T')}\n{b}\n{last[-1][:6000] if last else 'no mode set seen'}\n")
    return out


def measure(clips, ip):
    sw = [p for p, exe, _ in M.procs() if exe.endswith("/sway")]
    ch = [p for p, exe, _ in M.procs() if exe.endswith("/chrome/chrome")]
    for c in clips:
        stalls, at = -1, 0
        while at < .5 and stalls < 2:
            stalls += 1
            said = M.js(9222, M.PLAY_JS % repr(f"http://{ip}:{PORT}/{c}.mp4"), 15); time.sleep(4)
            at = M.js(9222, "document.getElementById('hdrtrial')?.currentTime") or 0
        a, b, t = M.gpu_ns(sw), M.gpu_ns(ch), time.time()
        r = M.js(9222, M.COUNT_JS % 8000, 15); dt = time.time() - t
        s, k = M.share(a, M.gpu_ns(sw), dt), M.share(b, M.gpu_ns(ch), dt)
        say(f"  {c:9} shown {r['shown']:5} a second, dropped {r['dropped']:3} in 8 s, page {r['page']:5} | GPU: sway {s.get('render', 0)}%, Chrome {k.get('render', 0)}%, "
            f"video {k.get('video', 0)}%" + (f" | restarted {stalls}x: it stalled" if stalls else "") + ("" if said == "playing" else f" | {said}"))
    M.js(9222, M.STOP_JS)


def one(name, ip):
    opts, what = TRIES[name]; t0 = time.time()
    say(f"\n{time.strftime('%T')} {name}: {what}")
    if opts is not None:
        if active("kiosk-hdr.service"): sh("systemctl", "stop", "kiosk-hdr.service")
        if name.endswith("-420") or os.path.exists(STATE):
            sh("systemctl", "stop", "kiosk.service")    # nothing may be drawing while the EDID changes
            if not edid(name.endswith("-420")): say("  the driver didn't take the EDID")
        write(ENV, (opts + " KIOSK_SWAY_LOG=/tmp/kiosk-hdr-sway.log\n").encode())
        quiet(write, DEBUG, b"4")                       # the driver logs the signal it sets up
        sh("systemctl", "start", "kiosk-hdr.service")
        up = ready(True, 60); quiet(write, DEBUG, b"0")
        if not up or not active("kiosk-hdr.service"):
            return say("  didn't come up" + ("" if active("kiosk-hdr.service") else "; it went back by itself"))
        say(f"  up after {time.time() - t0:.0f} s"); time.sleep(3)
    hdr = opts and "NORTH=on" in opts
    say(f"  Chrome says HDR: north {M.js(9222, M.HDR_JS)}, south {M.js(9223, M.HDR_JS)}")
    measure(["ocean-hdr", "ocean-sdr", "art-hdr" if hdr else "art-sdr"], ip)
    for tv, s in signal_out(t0).items(): say(f"  {tv}: {s}")


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]; order = args or ORDER
    if os.geteuid(): sys.exit("Run it with sudo.")
    if not debugfs(): sys.exit("No driver files under /sys/kernel/debug.")
    if any(a not in TRIES for a in order): sys.exit("Names: " + " ".join(TRIES))
    if "--back" in sys.argv:
        sh("systemctl", "stop", "kiosk-hdr-trial.service")
        return back()
    secs = 40 + 70 * len(order)
    if "--unit" not in sys.argv:
        if "client-formats" not in open(f"{P}/VERSIONS").read(): sys.exit("The mended sway isn't installed: sudo ~/kiosk-hdr/kiosk-hdr-install.sh")
        if active("kiosk-hdr-trial.service"): sys.exit("It is already running.")
        if not active("kiosk.service"): sys.exit("kiosk.service isn't on the TVs.")
        now = time.localtime(); m = now.tm_hour * 60 + now.tm_min
        if m <= 4 * 60 + 32 and m + secs / 60 >= 4 * 60 + 28: sys.exit("It would run into the 04:30 browser cycle: start it after 04:32.")
        if "--force" not in sys.argv:
            for port in (9222, 9223):
                if quiet(M.js, port, "window.__smCtl ? window.__smCtl.canReloadNow() : true", default=True) is False:
                    sys.exit("A TV is live. --force does it anyway.")
        me = [sys.executable, os.path.abspath(__file__)]
        open(OUT, "w").close(); u = pwd.getpwuid(os.stat(HERE).st_uid); os.chown(OUT, u.pw_uid, u.pw_gid)
        subprocess.run(["systemd-run", "-q", "--collect", "--unit=kiosk-hdr-trial", "--property=TimeoutStopSec=150", *me, "--unit", *order], check=True)
        return print(f"Running, about {secs // 60 + 1} minutes. Follow it: tail -f {OUT}")
    for s in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP): signal.signal(s, lambda *_: sys.exit(1))
    srv = None
    try:
        sh("systemctl", "stop", "kiosk-hdr-trial-safety.timer")
        subprocess.run(["systemd-run", "-q", "--collect", "--unit=kiosk-hdr-trial-safety", f"--on-active={secs + 240}", sys.executable, os.path.abspath(__file__), "--back"], check=True)
        ip = re.search(r"src (\S+)", sh("ip", "route", "get", "192.0.2.1"))[1]
        srv = subprocess.Popen([sys.executable, f"{HERE}/clip_server.py", str(PORT), ip], cwd=CLIPS)
        time.sleep(1)
        for name in order:
            try: one(name, ip)
            except Exception as e: say("  failed:", type(e).__name__, e)
    finally:
        for s in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP): signal.signal(s, signal.SIG_IGN)
        try: back()
        finally:
            sh("systemctl", "stop", "kiosk-hdr-trial-safety.timer")
            if srv: srv.terminate()


if __name__ == "__main__":
    main()
