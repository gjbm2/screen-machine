"""The TV page's layers, end to end in headless Chromium (owner, 24 Nov: "proper testing suites" for the publishing
pipeline; the page renders the screen's state document, art/screenState.ts).

A throwaway screen name gets a sequence of state documents, as the publisher writes them
(output/<screen>.state.json), and the page is checked against each one, sampling the DOM every 100 ms throughout:

1. a still: it shows, no <video> exists;
2. the same still with its own clip: the still stays the base, the clip plays over it (one <video>, faded in, laid in
   the still's frame) and is let go (no <video>) once it has faded back;
3. a new still reached through a transition from the one shown: the transition plays (one <video>), the new still
   lands under it, and nothing is left once it has faded;
4. throughout: never more than one <video>, and the base is never the clip.

The page is the running app's, which this can't change (look_only.py). The documents and their media (made here, in a
temporary folder) are answered in the browser: nothing is written to output/, and the screen name is not a configured
screen.

    python tools/ui_evals/display_layers.py [--base http://127.0.0.1:5000] [--headed]
"""
from __future__ import annotations

import argparse
import json
import mimetypes
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from playwright.sync_api import Route, sync_playwright

from look_only import look_only

MEDIA = "/output/_uitest/"
SCREEN = "uitest-layers"


def fixtures(folder: Path) -> dict:
    """Two stills (16:9) and a short clip and transition (960x540, 6 s)."""
    want = {"a": folder / "a.jpg", "b": folder / "b.jpg", "clip": folder / "clip.mp4",
            "transition": folder / "transition.mp4"}
    for pattern, dst in (("testsrc2", want["a"]), ("smptehdbars", want["b"])):
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"{pattern}=s=1920x1080", "-frames:v", "1",
                        "-q:v", "3", str(dst)], check=True)
    for dst, colour in ((want["clip"], "0x305070"), (want["transition"], "0x705030")):
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"color=c={colour}:s=960x540:d=6:r=30,format=yuv420p",
                        "-vf", "drawbox=x='mod(t*120,900)':y=200:w=60:h=60:color=white:t=fill", "-c:v", "libx264",
                        "-preset", "veryfast", "-movflags", "+faststart", str(dst)], check=True)
    return want


def url(p: Path) -> str:
    return MEDIA + p.name


class Output:
    """The screen's document and its media, as Flask serves them from output/ (part of a file when a range is asked)."""

    def __init__(self, folder: Path) -> None:
        self.folder = folder
        self.state: dict | None = None

    def write(self, state: dict) -> None:
        self.state = state

    def document(self, route: Route) -> None:
        route.fulfill(status=200, content_type="application/json", body=json.dumps(self.state))

    def media(self, route: Route) -> None:
        name = route.request.url.split("?")[0].rsplit("/", 1)[-1]
        data = (self.folder / name).read_bytes()
        kind = mimetypes.guess_type(name)[0]
        m = re.fullmatch(r"bytes=(\d+)-(\d*)", route.request.headers.get("range") or "")
        if not m:
            route.fulfill(status=200, content_type=kind, headers={"accept-ranges": "bytes"}, body=data)
            return
        a, b = int(m[1]), min(int(m[2] or len(data) - 1), len(data) - 1)
        route.fulfill(status=206, content_type=kind, body=data[a:b + 1],
                      headers={"accept-ranges": "bytes", "content-range": f"bytes {a}-{b}/{len(data)}"})


def doc(seq: int, still: Path, **kw) -> dict:
    return {"v": 1, "screen": SCREEN, "seq": seq, "at": time.time(),
            "still": {"url": url(still), "width": 1920, "height": 1080, "origin": f"{SCREEN}/{still.name}"},
            "clip": None, "transition": None, "video": None, **kw}


SAMPLE = """() => {
  const vids = [...document.querySelectorAll('video')];
  const clip = document.querySelector('[data-sm-clip]');
  const imgs = [...document.querySelectorAll('[data-sm-art] img')].map(i => i.getAttribute('src'));
  return {t: performance.now(), videos: vids.length, srcs: vids.map(v => v.getAttribute('src')),
          clipOpacity: clip ? getComputedStyle(clip).opacity : null, imgs};
}"""


def run(base: str, headed: bool, folder: Path) -> list[str]:
    fx = fixtures(folder)
    out = Output(folder)
    fails: list[str] = []
    samples: list[dict] = []

    def check(cond: bool, what: str) -> None:
        print(("ok    " if cond else "FAIL  ") + what, flush=True)
        if not cond:
            fails.append(what)

    out.write(doc(1, fx["a"]))
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=not headed, args=["--autoplay-policy=no-user-gesture-required"])
        page = browser.new_page(viewport={"width": 1280, "height": 720})
        look_only(page.context)
        page.route(f"**/output/{SCREEN}.state.json*", out.document)
        page.route(f"**{MEDIA}*", out.media)
        page.goto(f"{base}/display/{SCREEN}?kiosk=viewer", wait_until="domcontentloaded")

        def wait(pred, timeout_s: float) -> dict | None:
            end = time.time() + timeout_s
            while time.time() < end:
                s = page.evaluate(SAMPLE)
                samples.append(s)
                if pred(s):
                    return s
                page.wait_for_timeout(100)
            return None

        # 1. the still
        s = wait(lambda s: any(u and url(fx["a"]) in u for u in s["imgs"]), 15)
        check(bool(s), "1. the still is the base")
        check(bool(s) and s["videos"] == 0, "1. no <video> at rest" + (f" (found {s['srcs']})" if s and s["videos"] else ""))

        # 2. its clip, played over it and let go
        out.write(doc(2, fx["a"], clip={"url": url(fx["clip"]), "eased": True, "play_s": 6, "rest_s": [600, 600]}))
        s = wait(lambda s: s["videos"] == 1 and url(fx["clip"]) in s["srcs"][0], 35)
        check(bool(s), "2. the clip plays (one <video>)")
        s = wait(lambda s: s["clipOpacity"] == "1", 8)
        check(bool(s), "2. the clip fades in")
        check(bool(s) and any(u and url(fx["a"]) in u for u in s["imgs"]), "2. the still stays the base under it")
        s = wait(lambda s: s["videos"] == 0, 20)
        check(bool(s), "2. after it ends it fades back and the <video> is let go")
        s = wait(lambda s: s["videos"] > 0, 4)
        check(not s, "2. it rests (no new play straight away)")

        # 3. a new still through a transition from the one shown
        out.write(doc(3, fx["b"], transition={"url": url(fx["transition"]), "from": f"{SCREEN}/{fx['a'].name}",
                                          "to": f"{SCREEN}/{fx['b'].name}", "at": time.time()}))
        s = wait(lambda s: s["videos"] == 1 and url(fx["transition"]) in s["srcs"][0], 15)
        check(bool(s), "3. the transition plays (one <video>)")
        s = wait(lambda s: any(u and url(fx["b"]) in u for u in s["imgs"]) and s["videos"] == 0, 25)
        check(bool(s), "3. the new still lands and nothing is left playing")

        check(max(x["videos"] for x in samples) <= 1, f"4. never more than one <video> ({len(samples)} samples)")
        check(not any(url(fx["clip"]) in (u or "") for x in samples for u in x["imgs"]), "4. the clip is never the base")
        browser.close()
    return fails


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://127.0.0.1:5000")
    ap.add_argument("--headed", action="store_true")
    a = ap.parse_args()
    with tempfile.TemporaryDirectory(prefix="display-layers-") as d:
        fails = run(a.base.rstrip("/"), a.headed, Path(d))
    print(f"display_layers: {'PASS' if not fails else 'FAIL: ' + '; '.join(fails)}")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
