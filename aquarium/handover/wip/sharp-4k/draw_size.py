"""draw_size: how large each scene can be drawn on a card, up to true 4K, in its time and without changing its look.

  CUDA_DEVICE_ORDER=PCI_BUS_ID CUDA_VISIBLE_DEVICES=1 ~/.venvs/sm-stream/bin/python -m stream_service.tools.draw_size [--only a,b] [--full] [--minutes 9]

Most scenes were written at half size and scaled up; many have time to spare. For every scene that tools/calibrate.py has timed on this
card, the size that should take DRAW_MS is tried (once more, smaller, if it is over), beside the size it has now. The result goes into the
scene's entry in calibration.json: ``draw_scale``, ``draw_p95``, ``draw_look``. sessions.fit_scene draws at ``draw_scale`` when it is
there: only for a scene in its time whose small picture stays the same (``draw_look``: the mean difference of 240 x 135 pictures, 0..255).
Stops while a screen is live. Goes on where it stopped; --full measures again.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import pathlib
import time
import urllib.request

from stream_service.tools.calibrate import FPS, H, PLUGINS, RESULTS, W, _stats, _timed, _unwatch, load_class

DRAW_MS = 5.0           # of the 6 a scene may take: two scenes and a transition still share a frame with the encoder
LOOK = 2.5              # a small picture that differs by more has another look at another size
WORTH = 1.15            # less than this much larger is not worth it


def busy() -> bool:
    try:
        d = json.load(urllib.request.urlopen("http://127.0.0.1:8702/api/state", timeout=3))
        return bool(d.get("sessions"))
    except (OSError, ValueError):
        return False


def run(cls, ctx, scale: float) -> tuple[dict, list]:
    """Its time at 4K, and three small pictures."""
    from stream_service.tools.fxtest import Signals, drive
    cp, props = ctx.cp, cls.param_props()
    out = cp.zeros((H, W, 4), cp.uint8)
    s = cls()
    s.setup(ctx, cls.validate({"render_scale": scale}))
    _unwatch(s)
    drive(s, {k: v for k, v in (("energy", {"bind": "energy"}), ("pulse", {"kick": "beat", "amount": 1.0})) if k in props}, Signals())
    small, ms, at = [], [], [0]

    def frame(_):
        i = at[0]
        s._fx_t = 1.0 + i / FPS
        s.render(1.0 + i / FPS, 1 / FPS if i else 0.0, out)
        at[0] += 1
    try:
        _timed(cp, 15, frame)
        for _ in range(3):
            ms += _timed(cp, 20, frame)
            small.append(cp.asnumpy(out[..., :3].reshape(H // 16, 16, W // 16, 16, 3).astype(cp.float32).mean(axis=(1, 3))))
    finally:
        s.close()
    return _stats(ms), small


def one(cls, ctx, e: dict) -> dict:
    import numpy as np
    prop = cls.param_props().get("render_scale")
    if prop is None or getattr(cls, "fits_itself", False):
        return {"draw_why": "it has no size to set"}
    lo, hi = float(prop.get("minimum", 0.25)), min(1.0, float(prop.get("maximum", 1.0)))
    now = min(float(e.get("render_scale") or 1.0), float(e.get("fit_scale") or 1.0))
    st, a = run(cls, ctx, now)
    want = min(hi, now * math.sqrt(DRAW_MS / max(st["p95"], 0.05)))
    r = {"draw_now": now, "draw_now_p95": st["p95"]}
    for _ in range(2):
        want = max(lo, math.floor(want * 100) / 100)
        if want < now * WORTH:
            return {**r, "draw_why": "no time to spare"}
        st2, b = run(cls, ctx, want)
        look = float(np.mean([np.abs(x - y).mean() for x, y in zip(a, b)]))
        r.update(draw_try=want, draw_p95=st2["p95"], draw_look=round(look, 2))
        if st2["p95"] <= DRAW_MS * 1.05:
            return {**r, "draw_scale": want} if look <= LOOK else {**r, "draw_why": "it looks different at that size"}
        want *= math.sqrt(DRAW_MS / st2["p95"]) * 0.97
    return {**r, "draw_why": "no time to spare"}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--only", default="")
    ap.add_argument("--full", action="store_true")
    ap.add_argument("--minutes", type=float, default=9)
    o = ap.parse_args()
    from stream_service.gpu import RenderContext
    gpu = os.environ.get("CUDA_VISIBLE_DEVICES", "")
    if not gpu.isdigit():
        raise SystemExit("say which card: CUDA_DEVICE_ORDER=PCI_BUS_ID CUDA_VISIBLE_DEVICES=1")
    key, t0, only = f"gpu{gpu}", time.time(), {x for x in o.only.split(",") if x}
    names = [n for n, p in json.loads(RESULTS.read_text())["plugins"].items()
             if isinstance(p.get(key), dict) and p[key].get("p95") and (PLUGINS / "sources" / f"{n}.py").exists()
             and (not only or n in only) and (o.full or only or not ("draw_scale" in p[key] or "draw_why" in p[key]))]
    print(len(names), "scenes to measure on", key, flush=True)
    ctx = RenderContext(0, W, H, FPS, prealloc_buffers=0)
    for n in names:
        if time.time() - t0 > o.minutes * 60 or busy():
            print("stopping: out of time, or a screen is live", flush=True)
            break
        try:
            with ctx.device, ctx.stream:
                r = one(load_class("sources", PLUGINS / "sources" / f"{n}.py"), ctx, json.loads(RESULTS.read_text())["plugins"][n][key])
                ctx.cp.get_default_memory_pool().free_all_blocks()
        except Exception as x:  # one bad scene must not end the run
            r = {"draw_why": f"{type(x).__name__}: {str(x)[:120]}"}
        d = json.loads(RESULTS.read_text())                 # read again: the nightly calibration writes it too
        e = d["plugins"][n][key]
        for k in [k for k in e if k.startswith("draw_")]:
            del e[k]
        e.update(r)
        t = RESULTS.with_suffix(".draw.tmp")
        t.write_text(json.dumps(d, indent=1))
        t.replace(RESULTS)
        print(n, r, flush=True)


if __name__ == "__main__":
    main()
