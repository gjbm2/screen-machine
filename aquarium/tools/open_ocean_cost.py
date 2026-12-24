"""What thousands of small fish cost: the graphics card's side in the build session, the processor's side by a loop like the plug-in's own, and the reading of both.

    PY="aquarium/tools/builder_cpu.sh python -m aquarium.tools.open_ocean_cost"
    $PY dry                      # the whole Unreal script without Unreal, and every shader through Microsoft's compiler: before any job
    $PY loop                     # SMSchool.cpp's loop, and the engine's after it, written out in C++ and timed at 5,000 to 40,000 fish
    $PY read [DIR]               # the table of the last timed runs

As steps of a job in the one queue (aquarium/tools/unreal_jobs.py), which holds the session's lock for it:

    open_ocean_cost unreal --steps bring,materials,level,still --name oo_first [--show lod10 --percent 67 --size 2560x1440]
    open_ocean_cost unreal --steps cost --size 1920x1080 --percents 50,67 --moving lod10,lod20 --name oo_cost_1080

It never starts or stops the session; only open_ocean_*.hlsl and aq_open_ocean.py go into the project, and the reef's level is opened again at the end.
"""
from __future__ import annotations

import argparse
import csv
import shutil
import statistics as st
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from aquarium.tools.common import AQ, renders, win, workspace

SHADERS = AQ / "unreal" / "Shaders"


# ------------------------------------------------------------------------------------------------------------ without Unreal

def dry() -> bool:
    from aquarium.tools import unreal_dry as D
    u, rec = D.stand_in()
    ed = u.get_editor_subsystem.return_value
    ed.get_num_uv_channels.return_value, ed.set_lod_from_static_mesh.side_effect = 2, lambda sm, i, *a: i
    m = D.load("aq_open_ocean", rec)
    world, rows = ed.get_editor_world.return_value, m.fish_rows
    m.fish_rows = lambda first, count, size: rows(first, min(count, 20), size)      # enough to see that they are read and placed
    m.bring()
    m.materials()
    goes = ed.load_level.side_effect
    try:                                        # when the level does not open it must refuse to build
        ed.load_level.side_effect = ed.new_level.side_effect = None
        world.get_path_name.return_value = "/Game/Aquarium/Reef.Reef"
        m.level()
        rec.bad.append("level() did not refuse to work in the reef's level")
    except RuntimeError:
        pass
    ed.load_level.side_effect = ed.new_level.side_effect = goes
    world.get_path_name.return_value = m.LEVEL + ".FishTrial"
    m.level("south-screen", "lod10")
    m.still(str(rec.tmp))
    m.live({"SM_OpenOcean_Sardine18": 0})
    m.leave()
    sea = D.load("aq_open_water", rec)
    m.sardine(name="Sardine", water=sea._W)          # and the fish in a scene's own water
    wrong = D.report(rec) + D.compile_nodes(rec)
    print("dry run:", "clean" if not wrong else f"{wrong} wrong")
    return not wrong


LOOP = r"""
// The work of USMSchoolComponent::Pose (SMSchool.cpp) and of the engine's BatchUpdateInstancesTransforms after it, on types of the same sizes.
#include <chrono>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <thread>
#include <vector>
#include <algorithm>
#include <random>
using namespace std;
struct alignas(16) Transform { double q[4], t[4], s[4]; };            // FTransform: 96 bytes
struct Matrix { double m[4][4]; };                                   // FMatrix: 128 bytes
#pragma pack(push, 1)
struct Rec { float p[3]; int16_t q[4]; uint16_t phase, pect; uint8_t amp, pamp; int8_t bend; uint8_t flags; int8_t k[3]; uint8_t spare; };
#pragma pack(pop)
static_assert(sizeof(Rec) == 32, "");
static const int F = 18;
static float turns(uint16_t a, uint16_t b, float t) { float x = (a + int16_t(uint16_t(b - a)) * t) / 65536.f; return x - floorf(x); }
static float mix_(int a, int b, float t, float full, float least) { return min(max((a + (b - a) * t) / full, least), 1.f); }
struct School { vector<Rec> A, B; vector<Transform> now, before; vector<float> fl, scale; vector<Matrix> inst, prev; vector<uint8_t> dirty; vector<float> up; };
static void pose(School& S, int from, int to, float T) {
  for (int i = from; i < to; i++) {
    S.before[i] = S.now[i];
    float* f = &S.fl[size_t(i) * F];
    for (int v = 0; v < F; v += 2) if (v != 10) f[v + 1] = f[v];
    if (S.scale[i] <= 0 || (S.B[i].flags & 1)) { memset(S.now[i].s, 0, 32); continue; }
    const Rec &b = S.B[i], &a = S.A[i];
    float qa[4] = {float(a.q[0]), float(a.q[1]), float(a.q[2]), float(a.q[3])}, qb[4] = {float(b.q[0]), float(b.q[1]), float(b.q[2]), float(b.q[3])};
    float d = qa[0] * qb[0] + qa[1] * qb[1] + qa[2] * qb[2] + qa[3] * qb[3], sg = d < 0 ? -1.f : 1.f, q[4], n = 0;
    for (int c = 0; c < 4; c++) { q[c] = qa[c] * (1 - T) + sg * qb[c] * T; n += q[c] * q[c]; }
    n = 1.f / sqrtf(n);
    for (int c = 0; c < 4; c++) S.now[i].q[c] = q[c] * n;
    for (int c = 0; c < 3; c++) { S.now[i].t[c] = a.p[c] + (b.p[c] - a.p[c]) * T; S.now[i].s[c] = S.scale[i]; }
    f[0] = turns(a.phase, b.phase, T); f[6] = turns(a.pect, b.pect, T); f[2] = mix_(a.amp, b.amp, T, 255.f, 0.f); f[8] = mix_(a.pamp, b.pamp, T, 255.f, 0.f);
    f[4] = mix_(a.bend, b.bend, T, 127.f, -1.f);
    for (int c = 0; c < 3; c++) f[12 + 2 * c] = mix_(a.k[c], b.k[c], T, 127.f, -1.f);
  }
}
static void matrix(const Transform& t, Matrix& o) {
  double x = t.q[0], y = t.q[1], z = t.q[2], w = t.q[3], x2 = x + x, y2 = y + y, z2 = z + z;
  o.m[0][0] = (1 - (y * y2 + z * z2)) * t.s[0]; o.m[0][1] = (x * y2 + w * z2) * t.s[0]; o.m[0][2] = (x * z2 - w * y2) * t.s[0]; o.m[0][3] = 0;
  o.m[1][0] = (x * y2 - w * z2) * t.s[1]; o.m[1][1] = (1 - (x * x2 + z * z2)) * t.s[1]; o.m[1][2] = (y * z2 + w * x2) * t.s[1]; o.m[1][3] = 0;
  o.m[2][0] = (x * z2 + w * y2) * t.s[2]; o.m[2][1] = (y * z2 - w * x2) * t.s[2]; o.m[2][2] = (1 - (x * x2 + y * y2)) * t.s[2]; o.m[2][3] = 0;
  o.m[3][0] = t.t[0]; o.m[3][1] = t.t[1]; o.m[3][2] = t.t[2]; o.m[3][3] = 1;
}
static void batch(School& S, int n) { for (int i = 0; i < n; i++) { matrix(S.now[i], S.inst[i]); S.dirty[i] |= 1; matrix(S.before[i], S.prev[i]); } }
// what the render thread is handed: two 3x4 float matrices and the custom numbers of every fish, copied twice (the change set, then the upload)
static void upload(School& S, int n) {
  const int W = 24 + F;
  for (int i = 0; i < n; i++) { float* o = &S.up[size_t(i) * W];
    for (int r = 0; r < 4; r++) for (int c = 0; c < 3; c++) { o[r * 3 + c] = float(S.inst[i].m[r][c]); o[12 + r * 3 + c] = float(S.prev[i].m[r][c]); }
    memcpy(o + 24, &S.fl[size_t(i) * F], F * 4); }
  static vector<float> card; card.resize(S.up.size()); memcpy(card.data(), S.up.data(), size_t(n) * W * 4);
}
template <class Fn> static void timed(const char* name, int n, Fn f) {
  vector<double> t; for (int k = 0; k < 120; k++) { auto a = chrono::steady_clock::now(); f(k); t.push_back(chrono::duration<double, milli>(chrono::steady_clock::now() - a).count()); }
  sort(t.begin(), t.end()); printf("%6d  %-34s median %6.3f ms   best %6.3f   95%% %6.3f\n", n, name, t[60], t[2], t[113]);
}
int main() {
  mt19937 g(1); uniform_real_distribution<float> u(0, 1);
  for (int n : {1000, 5000, 10000, 20000, 40000}) {
    School S; S.A.resize(n); S.now.resize(n); S.before.resize(n); S.fl.resize(size_t(n) * F); S.scale.assign(n, .18f); S.inst.resize(n); S.prev.resize(n); S.dirty.resize(n); S.up.resize(size_t(n) * (24 + F));
    for (auto& r : S.A) { for (float& p : r.p) p = u(g) * 900; float q[4], m = 0; for (float& c : q) { c = u(g) - .5f; m += c * c; } for (int c = 0; c < 4; c++) r.q[c] = int16_t(q[c] / sqrtf(m) * 32767);
      r.phase = uint16_t(u(g) * 65535); r.pect = 0; r.amp = 128; r.pamp = 60; r.bend = 10; r.flags = 0; r.k[0] = r.k[1] = r.k[2] = 0; }
    S.B = S.A; for (auto& r : S.B) { r.p[0] += 1; r.phase += 3000; }
    timed("our loop (Pose)", n, [&](int k) { pose(S, 0, n, (k % 7) / 7.f); });
    timed("the engine's (two matrices a fish)", n, [&](int) { batch(S, n); });
    timed("handing over to the card (a guess)", n, [&](int) { upload(S, n); });
  }
}
"""


def loop() -> None:
    with tempfile.TemporaryDirectory() as d:
        (Path(d) / "loop.cpp").write_text(LOOP)
        subprocess.run(["g++", "-O2", "-std=c++17", "-pthread", "-o", f"{d}/loop", f"{d}/loop.cpp"], check=True)
        subprocess.run([f"{d}/loop"], check=True)


# ------------------------------------------------------------------------------------------------------------ in the build session

def _profiles() -> list[Path]:
    from aquarium.tools import unreal_run as ur
    user = subprocess.run(["cmd.exe", "/c", "echo %LOCALAPPDATA%"], capture_output=True, text=True, cwd="/mnt/c").stdout.strip()
    local = Path(subprocess.run(["wslpath", user], capture_output=True, text=True).stdout.strip())
    return [f for p in (ur.proj_dir() / "Saved" / "Profiling" / "CSV", local / "UnrealEngine" / "5.9" / "Saved" / "Profiling" / "CSV") for f in p.glob("oo_*.csv")]


def unreal(a) -> None:
    from aquarium.tools import unreal_run as ur
    from aquarium.tools import unreal_server as us
    if not us.running():
        raise SystemExit("the build session is not running")
    with open(workspace() / "unreal" / "session.log", errors="replace") as f:
        if "-graphicsadapter=1" not in f.read(20000):
            raise SystemExit("this session was not started on the build card (--adapter 1): nothing done")
    for f in [*SHADERS.glob("open_ocean_*.hlsl"), AQ / "unreal" / "Python" / "aq_open_ocean.py"]:
        if f.name.startswith(("open_ocean_light", "open_ocean_fish")) or f.suffix == ".py":        # another builder may have half-written ones beside them
            shutil.copyfile(f, ur.proj_dir() / f.relative_to(AQ / "unreal"))
    load = "import importlib, aq_open_ocean\nimportlib.reload(aq_open_ocean)\n"
    steps, (w, h) = a.steps.split(","), (int(x) for x in a.size.split("x"))
    out = renders() / "unreal" / a.name

    def run(call: str) -> None:
        print(call[:160], flush=True)
        if not us.session(load + "aq_open_ocean." + call):
            raise SystemExit(1)

    def drawn(call: str) -> None:
        out.mkdir(parents=True, exist_ok=True)
        for f in [*out.glob("*.png"), *out.glob("*.jp*g"), *out.glob("oo_*.csv"), out / "done.txt"]:
            f.unlink(missing_ok=True)
        with ur.gpu_lock():
            t0 = time.time()
            run(call)
            while not (out / "done.txt").exists() and time.time() - t0 < a.timeout:
                time.sleep(.5)
        done = (out / "done.txt").read_text() if (out / "done.txt").exists() else "timed out"
        print(f"{done} after {time.time() - t0:.0f} s: {out}", flush=True)
        if "cost" in steps:
            time.sleep(2)
            for f in _profiles():
                if f.stat().st_mtime > t0:
                    shutil.move(f, out / f.name)
            for f in sorted(out.glob("*.jp*g"))[:-1]:          # the pictures only kept the engine drawing
                f.unlink()
        if done != "ok":
            raise SystemExit(1)

    try:
        if "bring" in steps:
            run("bring()")
        if "materials" in steps or "level" in steps:       # what is judged wears the shaders as they are now
            run("materials()")
        if "level" in steps:
            run(f"level({a.screen!r}, {a.show!r})")
        if "still" in steps:
            drawn(f"still(r'{win(out)}', {w}, {h}, {a.percent})")
        if "cost" in steps:
            shows = [x for x in a.shows.split(",") if x] or None
            drawn(f"cost(r'{win(out)}', {w}, {h}, {tuple(float(p) for p in a.percents.split(','))}, {shows!r}, {tuple(x for x in a.moving.split(',') if x)!r})")
            table(out)
        if "live" in steps:
            run("live({'SM_OpenOcean_Sardine18': 14})")
    finally:
        us.session(load + "aq_open_ocean.leave()")


def profile(path: Path) -> dict[str, float]:
    """Medians of one timed trial. The profiler learns of columns as it goes: the last line that is a header has them all."""
    csv.field_size_limit(10 ** 9)
    rows = [r for r in csv.reader(open(path, errors="replace")) if r]
    heads = [r for r in rows if r[0] == "EVENTS"]
    head = max(heads, key=len)
    data = [r for r in rows if r[0] != "EVENTS" and len(r) > 20][3:]

    def number(r, i):
        try:
            return float(r[i])
        except (ValueError, IndexError):
            return 0.0
    return {n: st.median([number(r, i) for r in data]) for i, n in enumerate(head) if data and n}


def table(folder: Path) -> None:
    """Each trial less the same picture without fish. The card's clock wanders and other programs use it: every trial is put to the clock of its empty one by
    the upscaler's time, which does not depend on what is seen, and the time that no pass owns up to is left out."""
    got = {f.stem[3:]: profile(f) for f in sorted(folder.glob("oo_*.csv"), key=lambda f: f.stat().st_mtime)}
    base = {k.split("_", 1)[1]: v for k, v in got.items() if k.startswith(("none_", "none-again_"))}         # the later one if there are two: the first of a run may not have settled
    print(f"{'trial':26s} {'card':>6s} {'fish':>6s} | {'base':>6s} {'veloc.':>6s} {'Nanite':>6s} {'rest':>6s} {'clock':>6s} | processor: game's thread {'batch':>6s} {'end':>6s}  workers {'culling':>7s}")
    for k, v in got.items():
        b = base.get(k.replace("moving_", "").replace("fine_", "").split("_", 1)[1])
        if not b:
            continue
        clock = v[UPSCALER] / b[UPSCALER]
        more = {n[4:]: v[n] / clock - b.get(n, 0) for n in v if n.startswith("GPU/") and n != "GPU/Unaccounted"}
        nanite, fish = sum(x for n, x in more.items() if "Nanite" in n), sum(more.values())
        plain, veloc = more.get("Basepass", 0), more.get("RenderVelocities", 0)
        cpu = lambda q: sum(x - b.get(n, 0) for n, x in v.items() if n.startswith(("Exclusive/", "SceneCulling/")) and n.endswith(q))      # noqa: E731
        print(f"{k:26s} {sum(x for n, x in v.items() if n.startswith('GPU/')):6.2f} {fish:6.2f} | {plain:6.2f} {veloc:6.2f} {nanite:6.2f} {fish - plain - veloc - nanite:6.2f} {clock:6.2f} | "
              f"{'':25s}{cpu('GameThread/UInstancedStaticMeshComponent_BatchUpdateInstancesTransforms'):6.2f} {cpu('GameThread/EndOfFrameUpdates'):6.2f}          {cpu('AllWorkers/PostSceneUpdate'):7.2f}")
    print("ms, medians. card: all of it, as it ran")


UPSCALER = "GPU/TemporalSuperResolution"


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("what", choices=["dry", "loop", "unreal", "read"])
    ap.add_argument("folder", nargs="?", type=Path)
    ap.add_argument("--steps", default="bring,materials,level,still")
    ap.add_argument("--name", default="oo_first")
    ap.add_argument("--screen", default="south-screen")
    ap.add_argument("--show", default="lod10")
    ap.add_argument("--shows", default="", help="cost: which schools (aq_open_ocean.SCHOOLS); nothing: all")
    ap.add_argument("--moving", default="")
    ap.add_argument("--size", default="2560x1440")
    ap.add_argument("--percent", type=float, default=67)
    ap.add_argument("--percents", default="50,67")
    ap.add_argument("--timeout", type=int, default=420)
    a = ap.parse_args()
    if a.what == "dry":
        sys.exit(0 if dry() else 1)
    if a.what == "loop":
        return loop()
    if a.what == "read":
        return table(a.folder or renders() / "unreal" / a.name)
    unreal(a)


if __name__ == "__main__":
    main()
