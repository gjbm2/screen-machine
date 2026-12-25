#!/usr/bin/env python3
"""Tries versions of the HDR kiosk on the north TV, or shows it to somebody, and always ends on kiosk.service, checked clean.

  sudo python3 ~/kiosk-hdr/trial/tv_trial.py                  true 10 bit, without and with the colour matrix: about 2 minutes
  sudo python3 ~/kiosk-hdr/trial/tv_trial.py off mended       other tries, by name (about 45 s each)
  sudo python3 ~/kiosk-hdr/trial/tv_trial.py --show           for the room: four captioned clips, 20 s each, twice; about 3 minutes
  sudo python3 ~/kiosk-hdr/trial/tv_trial.py --show 10bit-colour     the same in another version
  sudo python3 ~/kiosk-hdr/trial/tv_trial.py --back           stop it and go back to kiosk.service now

Both TVs restart for each try. It runs on as a unit of its own (kiosk-hdr-trial), so a lost connection doesn't matter; results in
trial/result.txt, the driver's own words in trial/driver.log. A second unit (kiosk-hdr-trial-safety) goes back if this one dies. Options go
in /run; the HDR kiosk's own stop step takes back whatever it told the driver. It doesn't start if it would run into the 04:30 browser
cycle, or while a TV is live (--force)."""
import glob, json, os, pwd, re, signal, subprocess, sys, time, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import measure as M

P, ENV, OUT = "/opt/kiosk-hdr", "/run/kiosk-hdr-trial.env", f"{HERE}/result.txt"
SIGNAL = f"{P}/libexec/kiosk/kiosk-hdr-signal"
CLIPS, PORT, DEBUG = f"{HERE}/../clips", 8099, "/sys/module/drm/parameters/debug"
ON = "KIOSK_HDR_NORTH=on KIOSK_HDR_SOUTH=off KIOSK_10BIT_NORTH=off "
TRIES = {   # name: (options, what it is)
    "old": (None, "today's kiosk, untouched"),
    "off": ("KIOSK_HDR_NORTH=off KIOSK_HDR_SOUTH=off", "new stack, HDR off"),
    "shipped": (ON + "KIOSK_HIDE_F16=0 KIOSK_HIDE_CCS=0 KIOSK_TELL_ALL=1", "HDR on north, the first version (drops frames)"),
    "mended": (ON, "HDR on north, 8 bit on the cable"),
    "10bit": (ON + "KIOSK_10BIT_NORTH=on KIOSK_10BIT_COLOUR=off", "HDR on north, 10 bit as 4:2:0, the driver's own colours"),
    "10bit-colour": (ON + "KIOSK_10BIT_NORTH=on", "HDR on north, 10 bit as 4:2:0, colours put right"),
    "half-float": (ON + "KIOSK_HIDE_F16=0", "HDR on north, Chrome draws plain half float"),
    "copy": (ON + "KIOSK_VIDEO=copy", "as mended, Chrome's other video path (bad: art at 11 a second)"),
}
ORDER = ["10bit", "10bit-colour"]
TURNS = next((int(a[8:]) for a in sys.argv if a.startswith("--turns=")), 2)     # --show: how often the four clips go round, 80 s each time
SHOW = [("ocean-sdr", "1 of 4: ocean, ordinary picture (SDR)"), ("ocean-hdr", "2 of 4: ocean, HDR"),
        ("art-sdr", "3 of 4: artwork, ordinary picture (SDR)"), ("art-hdr", "4 of 4: artwork, HDR")]
# The next clip starts under the present one and takes over when it moves, so there is no black between them. Caption: the art overlays' size.
SHOW_JS = """(async()=>{const s='position:fixed;inset:0;',o=document.getElementById('hdrtrial'),d=document.createElement('div');d.style.cssText=s+'z-index:2147483646;background:#000';
const v=document.createElement('video');v.muted=v.loop=v.playsInline=true;v.style.cssText=s+'width:100vw;height:100vh;object-fit:contain';v.src=%s;
const c=document.createElement('div');c.textContent=%s;c.style.cssText='position:absolute;left:2vw;bottom:3vh;padding:.4em .8em;border-radius:.3em;background:rgba(0,0,0,.55);color:#ddd;font:1.04vw system-ui,sans-serif';
d.append(v,c);document.body.appendChild(d);try{await v.play()}catch(e){d.remove();return 'play: '+e}
for(let i=0;i<50&&v.currentTime<.05;i++)await new Promise(r=>setTimeout(r,100));o?.remove();d.id='hdrtrial';d.style.zIndex=2147483647;return v.currentTime>0?'playing':'not moving'})()"""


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


def ready(new, secs):
    """Both TVs' Chromes answer with a loaded page, and are the new stack's, or the old one's."""
    mine = re.search(r"Google Chrome (\S+)", open(f"{P}/VERSIONS").read())[1]
    def ok(port):
        v = urllib.request.urlopen(f"http://127.0.0.1:{port}/json/version", timeout=2).read().decode()
        return (f"Chrome/{mine}" in v) == new and M.js(port, "document.readyState", 3) == "complete"
    end = time.time() + secs
    while time.time() < end:
        if quiet(ok, 9222) and quiet(ok, 9223): return True
        time.sleep(1)
    return False


def back():
    """kiosk.service on the TVs, and nothing of the HDR kiosk left in the driver."""
    quiet(os.remove, ENV); quiet(write, DEBUG, b"0")
    sh("systemctl", "start", "kiosk.service")          # the HDR kiosk's stop step clears what it told the driver, before this one starts
    good = ready(False, 60)
    if not good:
        sh("systemctl", "restart", "kiosk.service"); good = ready(False, 60)
    time.sleep(3); clean = sh(SIGNAL) or "NOT CLEAN: couldn't read it"
    if "is set" in clean:                               # the TV would show SDR art as if it were HDR: once more, from a stopped kiosk
        say(" ", clean, "- clearing it again")
        sh("systemctl", "stop", "kiosk.service"); say(" ", sh(SIGNAL, "clear")); sh("systemctl", "start", "kiosk.service")
        good = ready(False, 60); time.sleep(3); clean = sh(SIGNAL) or "NOT CLEAN: couldn't read it"
    quiet(lambda: M.js(9222, M.STOP_JS))
    say(f"{time.strftime('%T')} back on kiosk.service: {sh('systemctl', 'is-active', 'kiosk.service')}, both pages up: {good}, driver: {clean}")


def signal_out(since):
    """What the driver sends to each TV: from its state dump at the mode set, and from its own list of what is showing now."""
    out = {}
    dump = sh("journalctl", "-k", "-o", "cat", f"--since=@{int(since)}")
    info = open(next(iter(glob.glob("/sys/kernel/debug/dri/*/i915_display_info")))).read()
    for tv, conn in (("north", "HDMI-A-1"), ("south", "HDMI-A-2")):
        b = next((b for b in re.split(r"(?m)^(?=\[CRTC:)", info) if conn in b.split("Connector info")[0]), "")
        pipe = (re.search(r"pipe (\w)\]", b) or [0, "?"])[1]
        bpp, plane = re.search(r"bpp=(\d+)", b), re.search(r"type=PRI.*?\[FB:\d+\] (\S+) .*?,(0x[0-9a-f]+),(\d+x\d+)", b, re.S)
        last = [x for x in re.split(r"(?=\[CRTC:\d+:pipe \w\] enable: )", dump) if re.match(rf"\[CRTC:\d+:pipe {pipe}\] enable: yes", x)]
        shows = f"shows {f'{plane[1]} layout {plane[2]} {plane[3]}' if plane else '?'}"
        if not last: out[tv] = f"NO MODE SET seen, so this try proves nothing about the cable; pipe {bpp[1] if bpp else '?'} bits a pixel; {shows}"
        else:
            get = lambda rx: (re.findall(rx, last[-1]) or ["?"])[0]
            csc = re.findall(r"pipe csc: coefficients: (.+)", last[-1])
            out[tv] = (f"{get(r'output format: ([^,\s]+)')}, {int(bpp[1]) // 3 if bpp else '?'} bit, {get(r'port clock: (\d+)')} kHz, "
                       f"dithering {get(r'dithering: (\d+)')}, colour matrix {'on' if re.search('0x(?!0000)', ' '.join(csc)) else 'off'}; {shows}")
        if tv == "north":
            with open(f"{HERE}/driver.log", "a") as f: f.write(f"\n===== {time.strftime('%F %T')}\n{b}\n{last[-1][:9000] if last else 'no mode set seen'}\n")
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


def start(name):
    """Puts that version on the TVs; False if it didn't come up."""
    opts, what = TRIES[name]; t0 = time.time()
    say(f"\n{time.strftime('%T')} {name}: {what}")
    if opts is None: return True
    if active("kiosk-hdr.service"): sh("systemctl", "stop", "kiosk-hdr.service")
    write(ENV, (opts + " KIOSK_FRESH_MODE=1 KIOSK_SWAY_LOG=/tmp/kiosk-hdr-sway.log\n").encode())
    quiet(write, DEBUG, b"4")                           # the driver logs the signal it sets up
    sh("systemctl", "start", "kiosk-hdr.service")
    up = ready(True, 60); quiet(write, DEBUG, b"0")
    if not up or not active("kiosk-hdr.service"):
        return say("  didn't come up" + ("" if active("kiosk-hdr.service") else "; it went back by itself"))
    say(f"  up after {time.time() - t0:.0f} s; Chrome says HDR: north {M.js(9222, M.HDR_JS)}, south {M.js(9223, M.HDR_JS)}"); time.sleep(3)
    return True


def one(name, ip):
    t0 = time.time()
    if not start(name): return
    try: measure(["ocean-hdr", "ocean-sdr", "art-hdr" if "NORTH=on" in (TRIES[name][0] or "") else "art-sdr"], ip)
    finally:
        for tv, s in signal_out(t0).items(): say(f"  {tv}: {s}")


def show(name, ip):
    t0 = time.time()
    if not start(name): return
    for tv, s in signal_out(t0).items(): say(f"  {tv}: {s}")
    for turn in range(TURNS):
        for clip, caption in SHOW:
            t = time.time(); said = M.js(9222, SHOW_JS % (json.dumps(f"http://{ip}:{PORT}/{clip}.mp4"), json.dumps(caption)), 20)
            say(f"  {time.strftime('%T')} {caption}" + ("" if said == "playing" else f" | {said}")); time.sleep(max(0, 20 - (time.time() - t)))


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]; showing = "--show" in sys.argv
    order = args[:1] or ["mended"] if showing else args or ORDER
    if os.geteuid(): sys.exit("Run it with sudo.")
    if any(a not in TRIES for a in order): sys.exit("Names: " + " ".join(TRIES))
    if "--back" in sys.argv:
        sh("systemctl", "stop", "kiosk-hdr-trial.service")
        return back()
    secs = 55 + 80 * TURNS if showing else 40 + 60 * len(order)
    if "--unit" not in sys.argv:
        if not os.path.exists(SIGNAL): sys.exit("Install the new version first: sudo ~/kiosk-hdr/kiosk-hdr-install.sh")
        if active("kiosk-hdr-trial.service"): sys.exit("It is already running.")
        if not active("kiosk.service"): sys.exit("kiosk.service isn't on the TVs.")
        now = time.localtime(); m = now.tm_hour * 60 + now.tm_min
        if m <= 4 * 60 + 32 and m + secs / 60 >= 4 * 60 + 28: sys.exit("It would run into the 04:30 browser cycle: start it after 04:32.")
        if "--force" not in sys.argv:
            for port in (9222, 9223):
                if quiet(M.js, port, "window.__smCtl ? window.__smCtl.canReloadNow() : true", default=True) is False:
                    sys.exit("A TV is live. --force does it anyway.")
        open(OUT, "w").close(); u = pwd.getpwuid(os.stat(HERE).st_uid); os.chown(OUT, u.pw_uid, u.pw_gid)
        subprocess.run(["systemd-run", "-q", "--collect", "--unit=kiosk-hdr-trial", "--property=TimeoutStopSec=240", sys.executable, os.path.abspath(__file__),
                        "--unit", *(["--show", f"--turns={TURNS}"] if showing else []), *order], check=True)
        return print(f"Running, about {secs // 60} to {secs // 60 + 1} minutes. Follow it: tail -f {OUT}")
    for s in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP): signal.signal(s, lambda *_: sys.exit(1))
    srv = None
    try:
        sh("systemctl", "stop", "kiosk-hdr-trial-safety.timer")
        subprocess.run(["systemd-run", "-q", "--collect", "--unit=kiosk-hdr-trial-safety", f"--on-active={secs + 240}", sys.executable, os.path.abspath(__file__), "--back"], check=True)
        say(f"{time.strftime('%T')} before: driver: {sh(SIGNAL)}")
        ip = re.search(r"src (\S+)", sh("ip", "route", "get", "192.0.2.1"))[1]
        srv = subprocess.Popen([sys.executable, f"{HERE}/clip_server.py", str(PORT), ip], cwd=CLIPS)
        time.sleep(1)
        for name in order:
            try: (show if showing else one)(name, ip)
            except Exception as e: say("  failed:", type(e).__name__, e)
    finally:
        for s in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP): signal.signal(s, signal.SIG_IGN)
        try: back()
        finally:
            sh("systemctl", "stop", "kiosk-hdr-trial-safety.timer")
            if srv: srv.terminate()


if __name__ == "__main__":
    main()
