"""One job, some short commands in turn: whatever next.txt says when the slot comes."""
import subprocess, pathlib
for line in pathlib.Path("aquarium/handover/wip/platform/life/next.txt").read_text().splitlines():
    if line.strip():
        print("$", line, flush=True)
        r = subprocess.run(line, shell=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        print(r.stdout[-40000:], flush=True)
