"""A standard heat test for one GPU, so each cooling change is measured the same way (owner, 2 Dec: "a structured
investigation of the cooling issue" with the north TV's card, the Quadro P4000, which ran 89-90 C with its fan at 100%,
stuck at its base clock).

    ~/.venvs/sm-stream/bin/python tools/gpu_watch/heat_test.py --gpu 1 --label "before cleaning"
    ~/.venvs/sm-stream/bin/python tools/gpu_watch/heat_test.py --history          # every run so far, side by side

Three phases, each logged every second with nvidia-smi (temperature, fan, power, graphics clock, utilisation, clock
event reasons) for the GPU under test and, for reference, every other GPU:
  idle   --idle-s (120)  nothing of ours runs: where the card settles on its own (a hot idle = hot intake air)
  load   --load-s (480)  a fixed load: a CUDA kernel of float32 multiply-adds (CuPy RawKernel), flat out; its throughput (TFLOPS) is part of the
                         result: a card held back by heat does less work for the same load
  cool   --cool-s (180)  load off: how fast it sheds heat
Result (printed, and appended to ~/.local/state/screen-machine/gpu_heat_tests.jsonl with --label):
  idle C / W / fan; load steady state (its last third): C, W, fan, MHz, TFLOPS, share of seconds in thermal slowdown;
  C per W above idle ((T_load - T_idle) / (P_load - P_idle)); seconds to fall to idle + 10 C after the load.
Before it starts it waits (up to --wait-s) for the GPU to be free of other work: no live TV session on it (the renderer's
sessions), no other compute process listed, and the card under 10% busy for 20 s (under WSL other processes' GPU work
need not be listed). On PC22 the karaoke careful-pass lane keeps GPU 1 busy while songs wait for their pass: for a
standard run stop the song import first (kill -INT its python in the sm-karaoke-import screen; it resumes) and let the
lane finish the pass it is on. It never touches a live screen: a session on the
GPU at the start or during the run ends the run (marked "interrupted"). --anyway runs beside other work (marked
"shared": not comparable).
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import threading
import time
import urllib.request
from pathlib import Path
from typing import Any, Optional

os.environ.setdefault("CUDA_DEVICE_ORDER", "PCI_BUS_ID")     # CUDA's numbering = nvidia-smi's (as the renderer runs)
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

HISTORY = Path("~/.local/state/screen-machine/gpu_heat_tests.jsonl").expanduser()
FIELDS = ["index", "name", "temperature.gpu", "fan.speed", "power.draw", "clocks.gr", "utilization.gpu",
          "clocks_throttle_reasons.active"]
IDLE_UTIL = 10.0               # an idle phase busier than this (% util) or hungrier (W) wasn't idle: "shared"
IDLE_W = 30.0
THERMAL_BITS = 0x20 | 0x40     # SW thermal slowdown | HW thermal slowdown (nvidia-smi clocks_event_reasons)


def smi() -> list[dict]:
    out = subprocess.run(["nvidia-smi", f"--query-gpu={','.join(FIELDS)}", "--format=csv,noheader,nounits"],
                         capture_output=True, text=True, timeout=15).stdout
    rows = []
    for line in out.strip().splitlines():
        p = [x.strip() for x in line.split(",")]
        if len(p) < len(FIELDS):
            continue

        def num(x: str) -> Optional[float]:
            try:
                return float(x)
            except ValueError:
                return None
        rows.append({"index": int(p[0]), "name": p[1], "temp": num(p[2]), "fan": num(p[3]), "power": num(p[4]),
                     "mhz": num(p[5]), "util": num(p[6]), "reasons": int(p[7], 16) if p[7].startswith("0x") else 0})
    return rows


def compute_pids(gpu_index: int) -> list[str]:
    """Other processes using this GPU (nvidia-smi --query-compute-apps; under WSL every process shows, by uuid)."""
    uuid = subprocess.run(["nvidia-smi", "-i", str(gpu_index), "--query-gpu=uuid", "--format=csv,noheader"],
                          capture_output=True, text=True, timeout=15).stdout.strip()
    out = subprocess.run(["nvidia-smi", "--query-compute-apps=pid,gpu_uuid", "--format=csv,noheader"],
                         capture_output=True, text=True, timeout=15).stdout
    me = str(os.getpid())
    pids = {p.split(",")[0].strip() for p in out.strip().splitlines() if uuid and uuid in p}
    return sorted(pids - {me})


def live_session_on(gpu_index: int) -> Optional[str]:
    """A renderer session on this GPU that isn't over (the TVs), or None. No answer from the renderer: assume none."""
    try:
        import smconfig
        url = smconfig.url("stream").rstrip("/") + "/api/sessions"
        with urllib.request.urlopen(url, timeout=5) as r:          # noqa: S310 - this machine's renderer
            for s in json.load(r).get("sessions") or []:
                if s.get("gpu") == gpu_index and s.get("state") not in ("ended", "failed"):
                    return f"{s.get('screen')} ({s.get('state')})"
    except Exception:  # noqa: BLE001
        return None
    return None


def renderer_pids() -> set[str]:
    out = subprocess.run(["pgrep", "-f", "stream_service"], capture_output=True, text=True).stdout
    return set(out.split())


def quiet_for(gpu_index: int, secs: float) -> bool:
    """The GPU under IDLE_UTIL % busy for ``secs`` (sampled each second): actually idle, whatever is listed."""
    t0 = time.time()
    while time.time() - t0 < secs:
        g = next((x for x in smi() if x["index"] == gpu_index), None)
        if g is None or (g["util"] or 0) > IDLE_UTIL:
            return False
        time.sleep(1.0)
    return True


class Sampler(threading.Thread):
    def __init__(self) -> None:
        super().__init__(daemon=True)
        self.rows: list[dict] = []
        self.stop = threading.Event()
        self.phase = "idle"

    def run(self) -> None:
        while not self.stop.is_set():
            t = time.time()
            try:
                for g in smi():
                    self.rows.append({**g, "t": round(t, 2), "phase": self.phase})
            except Exception:  # noqa: BLE001
                pass
            self.stop.wait(max(0.0, 1.0 - (time.time() - t)))


class Load(threading.Thread):
    """A flat-out float32 multiply-add kernel on one GPU (no cuBLAS or cuRAND needed); counts what it got done."""

    def __init__(self, gpu_index: int, n: int = 4096) -> None:
        super().__init__(daemon=True)
        self.gpu_index, self.n = gpu_index, n
        self.stop = threading.Event()
        self.flops = 0.0
        self.error: Optional[str] = None
        self.device_name: Optional[str] = None

    KERNEL = r"""
    extern "C" __global__ void burn(float *out, int iters) {
        int i = blockIdx.x * blockDim.x + threadIdx.x;
        float a = 1.0f + i * 1e-7f, b = 0.999999f, c = 1e-7f, d = 0.5f;
        for (int k = 0; k < iters; k++) {           // 4 independent FMA chains: the ALUs stay busy
            a = fmaf(a, b, c); d = fmaf(d, b, c); b = fmaf(b, 1.0000001f, -1e-8f); c = fmaf(c, 0.9999999f, 1e-9f);
        }
        out[i] = a + b + c + d;
    }
    """

    def run(self) -> None:
        try:
            import cupy as cp
            with cp.cuda.Device(self.gpu_index):
                self.device_name = cp.cuda.runtime.getDeviceProperties(self.gpu_index)["name"].decode()
                k = cp.RawKernel(self.KERNEL, "burn")
                threads, blocks, iters = 256, 4096, 20000
                out = cp.zeros(threads * blocks, dtype=cp.float32)
                per = 2.0 * 4 * iters * threads * blocks           # 4 FMAs a loop, 2 flops each
                while not self.stop.is_set():
                    k((blocks,), (threads,), (out, cp.int32(iters)))
                    cp.cuda.Stream.null.synchronize()
                    self.flops += per
        except Exception as e:  # noqa: BLE001
            self.error = f"{type(e).__name__}: {e}"


def summarise(rows: list[dict], gpu: int, load_s: float, flops: float) -> dict:
    mine = [r for r in rows if r["index"] == gpu]

    def phase(p: str, last_frac: float = 1.0) -> list[dict]:
        rs = [r for r in mine if r["phase"] == p]
        return rs[int(len(rs) * (1 - last_frac)):] if rs else []

    def mean(rs: list[dict], k: str) -> Optional[float]:
        v = [r[k] for r in rs if isinstance(r.get(k), (int, float))]
        return round(sum(v) / len(v), 1) if v else None
    idle, load_all, load_ss, cool = phase("idle", 0.5), phase("load"), phase("load", 1 / 3), phase("cool")
    out = {
        "idle": {"temp_c": mean(idle, "temp"), "power_w": mean(idle, "power"), "fan_pct": mean(idle, "fan")},
        "load": {"temp_c": mean(load_ss, "temp"), "temp_max_c": max((r["temp"] or 0 for r in load_all), default=None),
                 "power_w": mean(load_ss, "power"), "fan_pct": mean(load_ss, "fan"), "mhz": mean(load_ss, "mhz"),
                 "util_pct": mean(load_ss, "util"),
                 "thermal_slowdown_share": round(sum(1 for r in load_all if r["reasons"] & THERMAL_BITS)
                                                 / max(1, len(load_all)), 2),
                 "tflops": round(flops / max(1e-6, load_s) / 1e12, 2)},
    }
    ti, tl, pi, pl = out["idle"]["temp_c"], out["load"]["temp_c"], out["idle"]["power_w"], out["load"]["power_w"]
    out["c_per_w"] = round((tl - ti) / (pl - pi), 3) if None not in (ti, tl, pi, pl) and pl - pi > 5 else None
    if cool and ti is not None:
        t0 = cool[0]["t"]
        hit = next((r["t"] for r in cool if r["temp"] is not None and r["temp"] <= ti + 10), None)
        out["cool_to_idle_plus_10_s"] = round(hit - t0) if hit else None
    others = {}
    for r in rows:
        if r["index"] != gpu and r["phase"] == "load":
            o = others.setdefault(r["index"], {"name": r["name"], "temps": []})
            o["temps"].append(r["temp"])
    out["others_during_load"] = {i: {"name": o["name"], "temp_c": round(sum(t for t in o["temps"] if t) /
                                                                       max(1, len([t for t in o["temps"] if t])), 1)}
                                 for i, o in others.items()}
    return out


def history() -> int:
    if not HISTORY.exists():
        print("no runs yet")
        return 0
    print(f"{'when':16s} {'gpu':4s} {'label':28s} {'idle C/W/fan':16s} {'load C':7s} {'W':6s} {'fan':5s} {'MHz':6s} "
          f"{'TFLOPS':7s} {'slow%':6s} {'C/W':6s} {'cool s':6s} {'status'}")
    for line in HISTORY.read_text().splitlines():
        try:
            r = json.loads(line)
        except ValueError:
            continue
        s, i, ld = r.get("summary") or {}, (r.get("summary") or {}).get("idle") or {}, (r.get("summary") or {}).get("load") or {}
        print(f"{r.get('when', '?'):16s} {str(r.get('gpu')):4s} {str(r.get('label'))[:28]:28s} "
              f"{str(i.get('temp_c'))}/{str(i.get('power_w'))}/{str(i.get('fan_pct')):<6s} {str(ld.get('temp_c')):7s} "
              f"{str(ld.get('power_w')):6s} {str(ld.get('fan_pct')):5s} {str(ld.get('mhz')):6s} {str(ld.get('tflops')):7s} "
              f"{str(round(100 * (ld.get('thermal_slowdown_share') or 0))):6s} {str(s.get('c_per_w')):6s} "
              f"{str(s.get('cool_to_idle_plus_10_s')):6s} {r.get('status')}")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--gpu", type=int, help="nvidia-smi index of the GPU to test")
    ap.add_argument("--label", default="", help="what changed, e.g. 'side panel off'")
    ap.add_argument("--idle-s", type=float, default=120.0)
    ap.add_argument("--load-s", type=float, default=480.0)
    ap.add_argument("--cool-s", type=float, default=180.0)
    ap.add_argument("--wait-s", type=float, default=900.0, help="how long to wait for the GPU to be free")
    ap.add_argument("--anyway", action="store_true", help="run beside other work (result marked shared)")
    ap.add_argument("--history", action="store_true", help="print every run so far and stop")
    ap.add_argument("--no-record", action="store_true", help="don't append to the history (a trial)")
    a = ap.parse_args()
    if a.history:
        return history()
    if a.gpu is None:
        print("which GPU? (--gpu N):")
        for g in smi():
            print(f"  {g['index']}: {g['name']}, {g['temp']} C, fan {g['fan']}%")
        return 2
    gpu = a.gpu
    status = "standard"
    # 1. the GPU free of other work
    t0 = time.time()
    while True:
        live = live_session_on(gpu)
        others = [p for p in compute_pids(gpu) if p not in renderer_pids() or live]
        if not live and not others and quiet_for(gpu, 20.0):
            break
        if not live and not others:
            others = ["(none listed, but the card is busy: under WSL a process's GPU work need not be listed)"]
        if a.anyway and not live:
            status = "shared"
            print(f"running beside other work on GPU {gpu} (pids {', '.join(others)}): not comparable", flush=True)
            break
        if time.time() - t0 > a.wait_s:
            print(f"GPU {gpu} still busy after {a.wait_s:.0f} s ({'a live screen: ' + live if live else 'pids ' + ', '.join(others)}); "
                  f"not run (--anyway runs beside other work, never beside a live screen)")
            return 3
        print(f"waiting for GPU {gpu} to be free ({'a live screen: ' + live if live else 'pids ' + ', '.join(others)})",
              flush=True)
        time.sleep(15)
    # 2. idle, load, cool
    smp = Sampler()
    smp.start()
    print(f"idle {a.idle_s:.0f} s", flush=True)
    time.sleep(a.idle_s)
    load = Load(gpu)
    smp.phase = "load"
    t_load = time.time()
    load.start()
    print(f"load {a.load_s:.0f} s", flush=True)
    while time.time() - t_load < a.load_s:
        time.sleep(5)
        live = live_session_on(gpu)
        if live:
            status = "interrupted"
            print(f"a screen went live on GPU {gpu} ({live}): stopping the load", flush=True)
            break
        if load.error:
            break
    load.stop.set()
    load.join(timeout=30)
    load_s = time.time() - t_load
    if load.error:
        smp.stop.set()
        print(f"the load failed: {load.error}")
        return 4
    smp.phase = "cool"
    print(f"cool {a.cool_s:.0f} s", flush=True)
    time.sleep(a.cool_s if status != "interrupted" else 5)
    smp.stop.set()
    smp.join(timeout=5)
    summ = summarise(smp.rows, gpu, load_s, load.flops)
    # (under WSL another process's GPU work need not show in nvidia-smi's process list: 2 Dec the careful pass didn't.
    # The idle phase itself is the evidence: a card at more than IDLE_UTIL % or IDLE_W watts wasn't idle.)
    idle_rows = [r for r in smp.rows if r["index"] == gpu and r["phase"] == "idle"]
    busy_util = max((r["util"] or 0 for r in idle_rows), default=0)
    busy_w = (summ["idle"].get("power_w") or 0)
    if status == "standard" and (busy_util > IDLE_UTIL or busy_w > IDLE_W):
        status = "shared"
        print(f"the GPU wasn't idle before the load (up to {busy_util:.0f}% busy, {busy_w:.0f} W): not comparable",
              flush=True)
    rec = {"when": time.strftime("%Y-%m-%d %H:%M"), "gpu": gpu, "name": load.device_name, "label": a.label,
           "status": status, "phases_s": [a.idle_s, round(load_s), a.cool_s], "summary": summ, "samples": smp.rows}
    print(json.dumps({k: rec[k] for k in ("when", "gpu", "name", "label", "status")}))
    print(json.dumps(summ, indent=1))
    if not a.no_record:
        HISTORY.parent.mkdir(parents=True, exist_ok=True)
        with HISTORY.open("a") as f:
            f.write(json.dumps(rec) + "\n")
        print(f"recorded in {HISTORY}; compare: --history")
    return 0


if __name__ == "__main__":
    import smconfig.devices
    smconfig.devices.real("heat_test")          # it asks the live renderer whether a TV is on this GPU (smconfig/devices.py)
    sys.exit(main())
