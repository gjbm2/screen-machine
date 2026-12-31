"""Do the animals cast shadows? Fixed poses in pools built like the live ones (one component a species), rendered with and without them.
    shadow.py NAME [--sun ELEV | --night] [--view sand|beam] [--frames N] [--none] [--turn [FROM:TO]] [--school N] [--off] [--cvar k=v] [--calm]
Under the lock. Nothing stays in the level."""
import sys, time, json, argparse, csv, statistics as st
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[4]))
import numpy as np, yaml
from aquarium.service.daylight import Day
from aquarium.tools import day_stills as ds, unreal_run as ur, unreal_server as us
from aquarium.tools.common import renders, workspace, win

ap = argparse.ArgumentParser(); A = ap.add_argument
A("name"); A("--sun", type=float, default=70); A("--night", action="store_true"); A("--view", default="sand"); A("--frames", type=int, default=1)
A("--none", action="store_true"); A("--turn", nargs="?", const="0:100000"); A("--school", type=int, default=0); A("--off", action="store_true")
A("--cvar", action="append", default=[]); A("--calm", action="store_true"); A("--at", default="4.0,-1.2,-2.6"); A("--size", default="1280x720"); A("--warmup", type=int, default=40)
A("--percent", type=float, default=100); A("--scales", default="")
a = ap.parse_args()
S = np.array([float(v) for v in a.at.split(",")])            # the open sand, world metres
SCALE = {"eagle_ray": 1.12, "shark": 1.385, "parrotfish": 0.31, "chromis": 0.058, "anthias": 0.069, **json.loads(a.scales or "{}")}


def look(eye, to, hfov, aspect=16 / 9):
    f = (to - eye) / np.linalg.norm(to - eye); r = np.cross(f, [0, 1, 0]); r /= np.linalg.norm(r); u = np.cross(r, f)
    w = np.tan(np.radians(hfov / 2)); h = w / aspect; k = 0.3; c = eye + f * k
    return {"eye": eye.tolist(), "ll": (c - k * w * r - k * h * u).tolist(), "lr": (c + k * w * r - k * h * u).tolist(), "ul": (c - k * w * r + k * h * u).tolist()}


if a.view == "sand":
    view = look(S + [0, 1.35, 2.3], S + [0, 0.15, 0], 70)
else:                                                            # up into the water, where the beams are
    view = look(S + [0, 0.6, 3.0], S + [0, 2.0, -2.0], 70)

# who, (x, y above the sand, z), yaw in degrees on the picture (0: swims to the right), metres a second
rng = np.random.default_rng(4)
who = []
if a.view == "sand":
    who += [("eagle_ray", (-0.75, 0.40, -0.35), 25, 0.35), ("shark", (0.35, 1.00, -0.9), 0, 0.5), ("parrotfish", (0.55, 0.20, 0.35), 160, 0.2)]
    who += [("chromis", (0.15 + 0.35 * u, 0.12 + 0.35 * v, 0.55 + 0.25 * w), 10 + 20 * u, 0.12) for u, v, w in rng.random((14, 3))]
else:
    who += [("shark", (-0.4, 2.1, -1.6), 0, 0.5), ("eagle_ray", (0.9, 1.6, -1.2), 200, 0.3)]
    who += [("anthias", (-0.9 + 0.8 * u, 1.0 + 0.5 * v, -0.8 + 0.5 * w), 10 + 20 * u, 0.12) for u, v, w in rng.random((20, 3))]
if a.school:
    who = [("chromis", (-1.2 + 2.4 * u, 0.15 + 1.0 * v, -1.0 + 1.8 * w), 10 + 30 * u, 0.25) for u, v, w in rng.random((a.school, 3))]
if a.none:
    who = []
pools = {}
for m, p, yaw, v in who:
    pools.setdefault(m, []).append([*(float(q) for q in S + np.array(p)), float(yaw), v])

PLAY = '''
import unreal, math, aq_render, aq_fish, aq_level
from aq_lib import eal, log, setp, ROOT, MPC
POOLS, SCALE, OFF, TURN, SUN = {pools!r}, {scale!r}, {off!r}, {turn!r}, {sun!r}
class Pools(aq_fish.Play):
    def __init__(self):
        self.handle = self.start = self.parts = None
    def rows(self, m, n):
        t, out = max(n, 0) / 60.0, []
        for x, y, z, yaw, v in POOLS[m]:
            c, s = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
            x, z = x + c * v * (t - 1.0), z - s * v * (t - 1.0)         # at its place after a second; Unreal x = -z, y = x
            out.append(unreal.Transform(unreal.Vector(-100 * z, 100 * x, 100 * y), unreal.Rotator(roll=0, pitch=0, yaw=90 - yaw), unreal.Vector(*[SCALE[m]] * 3)))
        return out
    def place(self):
        st = aq_level.Stage()
        st.acts.destroy_actors([a for a in st.acts.get_all_level_actors() if str(a.get_actor_label()).startswith(("fish ", "pool "))])
        for m in POOLS:
            mesh = eal.load_asset(ROOT + "/Fish/" + m)
            c = st.instanced("pool " + m, mesh, [[0, 0, 0, 0, 0, 0, 1] + [0.3 * i % 1, 0.3 * i % 1, .5, .5, 0, 0, .2, .2, .3, .3, .37 * i % 1, 0] for i in range(len(POOLS[m]))], 12)
            c.get_owner().root_component.set_mobility(unreal.ComponentMobility.MOVABLE)
            setp(c, mobility=unreal.ComponentMobility.MOVABLE, affect_dynamic_indirect_lighting=False, affect_distance_field_lighting=False, cast_shadow=not OFF)
        log("pools", {{m: len(r) for m, r in POOLS.items()}})
    def tick(self, dt):
        w = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
        if not w:
            return
        if self.start is None:
            self.start, self.parts = 0, {{}}
            for a in unreal.GameplayStatics.get_all_actors_of_class(w, unreal.Actor):
                if str(a.get_actor_label()).startswith("pool "):
                    self.parts[str(a.get_actor_label())[5:]] = a.get_component_by_class(unreal.InstancedStaticMeshComponent)
            self.suns = unreal.GameplayStatics.get_all_actors_of_class(w, unreal.DirectionalLight)
            log("playing", list(self.parts), "shadow", [c.get_editor_property("cast_shadow") for c in self.parts.values()], "of", len(self.suns), "sun")
        self.start += 1
        for m, c in self.parts.items():
            c.batch_update_instances_transforms(0, self.rows(m, self.start - {warm}), True, True, True)
        lo, hi = TURN or (0, 0)                             # frames of the film
        k = min(self.start - {warm}, hi) - lo
        if k > 0 and self.start - {warm} <= hi:
            x, y, z = SUN
            self.suns[0].set_actor_rotation(unreal.MathLibrary.make_rot_from_x(unreal.Vector(z, -x + 0.0002 * k, -y)), False)
aq_render.Play = Pools
aq_render.render(r'{out}', {w}, {h}, {frames}, 60, {warmup}, {percent}, 'laptop', {cvars!r}, True)
'''
TIDY = "import aq_level\nst = aq_level.Stage()\nst.acts.destroy_actors([a for a in st.acts.get_all_level_actors() if str(a.get_actor_label()).startswith('pool ')])"
CMD = "import unreal\nfor c in %r:\n    unreal.SystemLibrary.execute_console_command(None, c)"

day = Day(yaml.safe_load(open("aquarium/scene/day.yaml"))); day.hour = 0.0 if a.night else 12.0
light = day.light(day.hour)
if not a.night:
    e = np.radians(a.sun); light["sun.dir"] = [float(np.cos(e)), float(np.sin(e)), 0.0]
if a.calm:
    light["mpc.Caustics"] = light["mpc.Rays"] = 0.0
if not us.running():
    sys.exit("no session")
ur.sync_project()
if not us.show(us.call(ds.OPEN)) or not us.session(ds.VIEW.format(cam=json.loads(json.dumps(ur.camera(view), default=float)))):
    sys.exit(1)
if not us.show(us.call(ds.LIGHT.format(light=light, built=day.built))):
    sys.exit(1)
out = renders() / "unreal" / ("night_shadow_" + a.name); out.mkdir(parents=True, exist_ok=True)
for f in [*out.glob("*.png"), out / "done.txt"]:
    f.unlink(missing_ok=True)
w, h = (int(v) for v in a.size.split("x"))
CSV = [workspace() / "unreal" / "Aquarium" / "Saved" / "Profiling" / "CSV", Path("/mnt/c/Users/Greg/AppData/Local/UnrealEngine/5.9/Saved/Profiling/CSV")]
had = {f for p in CSV for f in p.glob("*.csv")}
if a.school:
    us.call(CMD % (["r.GPUCsvStatsEnabled 1", "csvprofile start"],))
try:
    code = PLAY.format(pools=pools, scale=SCALE, off=a.off, turn=[int(v) for v in a.turn.split(':')] if a.turn else None, sun=light["sun.dir"], warm=a.warmup, out=win(out), w=w, h=h, frames=a.frames,
                       warmup=a.warmup, percent=a.percent, cvars={k: float(v) for k, v in (c.split("=") for c in a.cvar)})
    if not us.session(code):
        sys.exit(1)
    t0 = time.time()
    while not (out / "done.txt").exists() and time.time() - t0 < 900:
        time.sleep(.5)
    print("render", (out / "done.txt").read_text() if (out / "done.txt").exists() else "timed out", len(list(out.glob("*.png"))), "frames after %.0f s" % (time.time() - t0), out)
finally:
    if a.school:
        us.call(CMD % (["csvprofile stop"],))
    us.call(ds.DARK)
    us.session(TIDY)
if a.school:
    time.sleep(6)
    for f in {f for p in CSV for f in p.glob("*.csv")} - had:
        csv.field_size_limit(10 ** 9)
        rows = list(csv.reader(open(f, errors="replace"))); head = max(rows, key=len)

        def med(i):
            v = []
            for r in rows:
                try:
                    v.append(float(r[i]))
                except (ValueError, IndexError):
                    pass
            v = v[-a.frames:]
            return st.median(v) if v else 0
        t = sorted(((med(i), n) for i, n in enumerate(head) if n.startswith(("GPU", "RenderThreadTime", "GameThreadTime", "Exclusive/RenderThread"))), reverse=True)
        print(f.name, "; ".join(f"{n} {v:.2f}" for v, n in t if v > .15 or "hadow" in n))
