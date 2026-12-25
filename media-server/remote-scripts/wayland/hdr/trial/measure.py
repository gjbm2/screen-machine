"""What the bench (headless_bench.py) and the TV trial (tv_trial.py) share: a page's answers, frames shown, GPU time. Stdlib only."""
import base64, glob, json, os, re, socket, struct, time, urllib.request

PLAY_JS = """(async()=>{document.getElementById('hdrtrial')?.remove();const v=document.createElement('video');v.id='hdrtrial';
v.muted=true;v.loop=true;v.playsInline=true;v.style.cssText='position:fixed;inset:0;width:100vw;height:100vh;object-fit:contain;background:#000;z-index:2147483647';
v.src=%s;document.body.appendChild(v);try{await v.play()}catch(e){return 'play: '+e}return 'playing'})()"""
COUNT_JS = """(async()=>{const v=document.getElementById('hdrtrial');if(!v)return null;const a=v.getVideoPlaybackQuality(),t=performance.now();let n=0,go=true;
const f=()=>{n++;go&&requestAnimationFrame(f)};requestAnimationFrame(f);await new Promise(r=>setTimeout(r,%d));go=false;
const b=v.getVideoPlaybackQuality(),s=(performance.now()-t)/1000,d=b.droppedVideoFrames-a.droppedVideoFrames;
return {shown:+((b.totalVideoFrames-a.totalVideoFrames-d)/s).toFixed(1),dropped:d,page:+(n/s).toFixed(1),height:v.videoHeight}})()"""
STOP_JS = "document.getElementById('hdrtrial')?.remove();1"
HDR_JS = "matchMedia('(dynamic-range: high)').matches"


def page(port):
    with urllib.request.urlopen(f"http://127.0.0.1:{port}/json/list", timeout=3) as r:
        pages = [t for t in json.load(r) if t.get("type") == "page"]
    pages.sort(key=lambda t: "/display/" not in t.get("url", ""))
    return pages[0] if pages else None


def js(port, expr, timeout=10):
    """The value of a JavaScript expression in the page on that DevTools port."""
    path = "/" + page(port)["webSocketDebuggerUrl"].split("/", 3)[3]
    end = time.time() + timeout
    with socket.create_connection(("127.0.0.1", port), 5) as s:
        s.settimeout(timeout)
        s.sendall(f"GET {path} HTTP/1.1\r\nHost: 127.0.0.1:{port}\r\nUpgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Key: "
                  f"{base64.b64encode(os.urandom(16)).decode()}\r\nSec-WebSocket-Version: 13\r\n\r\n".encode())
        f = s.makefile("rb")
        while f.readline().strip():
            pass
        d = json.dumps({"id": 1, "method": "Runtime.evaluate",
                        "params": {"expression": expr, "awaitPromise": True, "returnByValue": True}}).encode()
        m = os.urandom(4)
        s.sendall(b"\x81" + (bytes([0x80 | len(d)]) if len(d) < 126 else b"\xfe" + struct.pack(">H", len(d))) + m
                  + bytes(c ^ m[i % 4] for i, c in enumerate(d)))
        while time.time() < end:
            h = f.read(2)
            if len(h) < 2:
                raise ConnectionError("closed")
            n = h[1] & 127
            n = struct.unpack(">H", f.read(2))[0] if n == 126 else struct.unpack(">Q", f.read(8))[0] if n == 127 else n
            r = json.loads(f.read(n) or b"{}")
            if r.get("id") == 1:
                return r.get("result", {}).get("result", {}).get("value")
    raise TimeoutError


def gpu_ns(pids):
    """GPU time used so far by each of those processes: {pid: {engine: ns}} (i915 per-client accounting)."""
    out = {}
    for p in pids:
        seen = {}
        for fd in glob.glob(f"/proc/{p}/fdinfo/*"):
            try:
                t = open(fd).read()
            except OSError:
                continue
            m = re.search(r"drm-client-id:\s*(\d+)", t)
            if m:
                seen[m[1]] = {k: int(v) for k, v in re.findall(r"drm-engine-([\w-]+):\s*(\d+) ns", t)}
        out[p] = {k: sum(c.get(k, 0) for c in seen.values()) for k in ("render", "video", "video-enhance")}
    return out


def share(a, b, secs):
    """GPU engine use between two gpu_ns() readings, percent of the time, '15% render, 9% video'."""
    d = {}
    for p in b:
        for k in b[p]:
            d[k] = d.get(k, 0) + b[p][k] - a.get(p, {}).get(k, 0)
    return {k: round(v / secs / 1e7) for k, v in d.items()}


def procs():
    """[(pid, exe, command line)] of every process whose exe we can read."""
    r = []
    for d in glob.glob("/proc/[0-9]*"):
        try:
            r.append((int(d[6:]), os.readlink(d + "/exe").replace(" (deleted)", ""), open(d + "/cmdline", "rb").read().replace(b"\0", b" ").decode(errors="replace")))
        except OSError:
            pass
    return r
