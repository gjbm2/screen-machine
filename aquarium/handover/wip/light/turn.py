"""What a turning sun costs: the same clip with the sun still and turning, timed pass by pass in the build session. Under the lock."""
import sys, time, csv, statistics as st
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[4]))

from aquarium.tools import day_stills, unreal_server as us
from aquarium.tools.common import workspace
TURN = '''
    if TURN:
        global _n
        _n += 1
        for s in of(unreal.DirectionalLight):
            s.set_actor_rotation(unreal.MathLibrary.make_rot_from_x(unreal.Vector(z, -x + 0.0003 * _n, -y)), False)
'''
src = day_stills.LIGHT
mark = '    x, y, z = LIGHT["sun.dir"]\n    vec ='
assert src.count(mark) == 1
CMD = "import unreal\nfor c in %r:\n    unreal.SystemLibrary.execute_console_command(None, c)"
found = lambda: set((workspace() / "unreal" / "Aquarium" / "Saved" / "Profiling" / "CSV").glob("*.csv")) | set(Path("/mnt/c/Users/Greg/AppData/Local/UnrealEngine/5.9/Saved/Profiling/CSV").glob("*.csv"))
size, frames = sys.argv[1], sys.argv[2]
for turn in (0, 1):
    day_stills.LIGHT = f"TURN, _n = {turn}, 0\n" + src.replace(mark, '    x, y, z = LIGHT["sun.dir"]\n' + TURN.replace("{", "{{").replace("}", "}}").lstrip("\n") + "    vec =")
    had = found()
    us.call(CMD % (["r.GPUCsvStatsEnabled 1", "csvprofile start"],))
    try:
        sys.argv[1:] = ["--day", str("aquarium/scene/day.yaml"), "0.7", "--name", f"turn{turn}", "--screen", "devtest-l", "--size", size, "--no-fish", "--warmup", "30", "--frames", frames]
        day_stills.main()
    finally:
        us.call(CMD % (["csvprofile stop"],))
    time.sleep(6)
    new = found() - had
    print("turning" if turn else "still", new)
    for f in new:
        csv.field_size_limit(10**9)
        rows = list(csv.reader(open(f, errors="replace")))
        head = max(rows, key=len)
        cols = {n: i for i, n in enumerate(head)}
        n = int(frames)
        data = [r for r in rows if len(r) >= len(head) - 1 and r is not head]
        def med(c):
            v = []
            for r in data:
                try: v.append(float(r[cols[c]]))
                except ValueError: pass
            v = [x for x in v[-n:]]
            return st.median(v) if v else 0
        t = sorted(((med(c), c) for c in cols if c.startswith("GPU")), reverse=True)[:14]
        print(len(data), "rows;", "; ".join(f"{c} {v:.2f}" for v, c in t), "| shadow:", "; ".join(f"{c} {med(c):.2f}" for c in cols if "hadow" in c and c.startswith("GPU")))
