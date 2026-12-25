#!/usr/bin/env python3
"""Off the TVs: plays a clip in one Chrome in a headless 4K60 sway of its own, about 15 s, and prints what happened.
  headless_bench.py NAME old|new CLIP [hdr] [two] [south] [chrome=old|new] [wlr=/lib.so] [prefix=/dir] [flag=--chrome-switch ...] [VAR=value ...]
It ends only what it started. Not while the 04:30 cycle runs."""
import collections, os, re, shutil, signal, subprocess, sys, tempfile, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import measure as M

name, stack, clip, rest = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4:]
P = next((a[7:] for a in rest if a.startswith("prefix=")), "/opt/kiosk-hdr")
which = next((a[7:] for a in rest if a.startswith('chrome=')), stack)
flags = [a[5:] for a in rest if a.startswith("flag=")]
D = tempfile.mkdtemp(prefix="hb-", dir="/tmp"); os.chmod(D, 0o700)
env = {k: v for k, v in os.environ.items() if k not in ("SWAYSOCK", "WAYLAND_DISPLAY", "DISPLAY")}
env.update(XDG_RUNTIME_DIR=D, WLR_BACKENDS="headless", WLR_LIBINPUT_NO_DEVICES="1", WLR_HEADLESS_OUTPUTS="2" if "two" in rest else "1")
new = stack == "new"
WL = next((a[4:] for a in rest if a.startswith("wlr=")), None)   # another libwlroots-0.20.so for sway alone
if new:
    env.update(WLR_RENDERER="vulkan", PATH=f"{P}/bin:" + env["PATH"])
cfg = "default_border none\noutput HEADLESS-1 mode --custom 3840x2160@60Hz position 0 0\noutput HEADLESS-2 mode --custom 3840x2160@60Hz position 3840 0\nworkspace 1 output HEADLESS-1\nworkspace 2 output HEADLESS-2\n"
if "hdr" in rest:
    cfg += "output HEADLESS-1 hdr on\n"; env["KIOSK_HEADLESS_HDR"] = "1"
env.update(a.split("=", 1) for a in rest if re.match(r"[A-Z][A-Z0-9_]*=", a))
open(f"{D}/c", "w").write(cfg)
open(f"{D}/p.html", "w").write('<body style="margin:0;background:#000;overflow:hidden">')
sway = subprocess.Popen((["env", f"LD_PRELOAD={WL}"] if WL and new else []) + [f"{P}/bin/sway" if new else "/usr/bin/sway", "-d", "--config", f"{D}/c"], env=env, stdout=open(f"{D}/sway.log", "w"), stderr=subprocess.STDOUT)
ch = None
srv = subprocess.Popen([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), "clip_server.py"), "8098"], cwd=os.path.expanduser("~/kiosk-hdr/clips"), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
try:
    for _ in range(40):
        time.sleep(.2)
        w = [f for f in os.listdir(D) if re.fullmatch(r"wayland-\d+", f)]; k = [f for f in os.listdir(D) if f.startswith("sway-ipc")]
        if w and k: break
    env.update(WAYLAND_DISPLAY=w[0], SWAYSOCK=f"{D}/{k[0]}")
    subprocess.run(["swaymsg", "-q", "workspace", "2" if "south" in rest else "1"], env=env)
    cenv = dict(env, WAYLAND_DEBUG="client")
    ch = subprocess.Popen([f"{'/opt/kiosk-hdr/chrome' if which == 'new' else '/opt/google/chrome'}/chrome", "--no-sandbox", "--ozone-platform=wayland", "--no-first-run", "--no-default-browser-check",
        "--noerrdialogs", "--kiosk", "--password-store=basic", "--disable-audio-output", "--autoplay-policy=no-user-gesture-required", "--use-gl=angle", "--use-angle=gl-egl",
        "--enable-features=AcceleratedVideoDecodeLinuxGL,AcceleratedVideoDecodeLinuxZeroCopyGL"] + (flags or []) + [f"--user-data-dir={D}/prof", "--remote-debugging-port=9341", f"file://{D}/p.html"],
        env=cenv, stdout=open(f"{D}/ch.log", "w"), stderr=subprocess.STDOUT)
    for _ in range(40):
        time.sleep(.4)
        try:
            if (M.page(9341) or {}).get("url", "").startswith("file:") and M.js(9341, "document.readyState") == "complete": break
        except OSError: pass
    # Off the TVs Chrome's hardware decoder now and then stops handing out pictures for good (DECODER_UNDERFLOW, both
    # stacks). That says nothing about pacing: start the clip again, up to 5 times, and mark a run it happened in.
    stalls = -1; at = 0
    while at < 1.5 and stalls < 5:
        stalls += 1; M.js(9341, M.PLAY_JS % repr(f"http://127.0.0.1:8098/{clip}.mp4"), 15)
        for _ in range(8):
            time.sleep(.5); at = M.js(9341, "document.getElementById('hdrtrial')?.currentTime") or 0
            if at > 1.5: break
    kids, todo, ps = {}, [ch.pid], {int(l.split()[0]): int(l.split()[1]) for l in subprocess.run(["ps", "-eo", "pid=,ppid="], capture_output=True, text=True).stdout.splitlines()}
    while todo:
        p = todo.pop(); kids[p] = 1; todo += [c for c, pp in ps.items() if pp == p]
    a1, a2, t = M.gpu_ns([sway.pid]), M.gpu_ns(kids), time.time()
    r = M.js(9341, M.COUNT_JS % 8000, 14); dt = time.time() - t
    b1, b2 = M.gpu_ns([sway.pid]), M.gpu_ns(kids)
    log = open(f"{D}/sway.log").read(); cl = open(f"{D}/ch.log", errors="replace").read()
    fm = collections.Counter()
    for q in re.findall(r"create_immed\(new id wl_buffer[#@]\d+, (\d+, \d+, \d+)", cl):
        x, y, f = map(int, q.split(", ")); fm[f"{x}x{y} {f.to_bytes(4, 'little').decode(errors='replace')}"] += 1
    sc = re.findall(r"Direct scan-out (\w+)", log)
    print(f"{name:22} {clip:9} restarts {stalls} {'STALLED ' if r['shown'] and r['shown'] + r['dropped'] / 8 < 50 else ''}shown {r['shown']:5} dropped {r['dropped']:3} page {r['page']:5} | sway {M.share(a1, b1, dt)} chrome {M.share(a2, b2, dt)} | "
          f"hdr={M.js(9341, M.HDR_JS)} scan-out {sc[-1] if sc else 'never'} ({len(sc)}) | buffers {dict(fm)}", flush=True)
finally:
    for p in (ch, sway, srv):
        if p and p.poll() is None:
            p.send_signal(signal.SIGTERM)
            try: p.wait(5)
            except subprocess.TimeoutExpired: p.kill()
    if "keep" in rest: print("kept", D)
    else: shutil.rmtree(D, ignore_errors=True)
