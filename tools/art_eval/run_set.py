"""A set of consecutive simulated nights of the art process (run_day.py), each handed the last one's variables, from a
cold start. One night per process, in order.

    python tools/art_eval/run_set.py <name> <schedule.json> <first YYYY-MM-DD> <nights>

Writes tools/art_eval/runs/<name>/day-*.json (every step of every night) and state.json (the variables as they stand).
A night already there is skipped, so a stopped run carries on.
"""
import datetime, os, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
name, schedule, first, nights = sys.argv[1], sys.argv[2], sys.argv[3], int(sys.argv[4])
out = os.path.join(HERE, "runs", name); os.makedirs(out, exist_ok=True)
day = datetime.date.fromisoformat(first)
for i in range(nights):
    d = (day + datetime.timedelta(days=i)).isoformat()
    if os.path.exists(os.path.join(out, f"day-{d}.json")):
        continue
    state = os.path.join(out, "state.json")
    r = subprocess.run([sys.executable, os.path.join(HERE, "run_day.py"), schedule, d, state if os.path.exists(state) else "-", out])
    if r.returncode:
        print(d, "FAILED, exit", r.returncode, flush=True); break
