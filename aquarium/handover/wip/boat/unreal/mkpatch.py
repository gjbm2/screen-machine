"""The three patches again, from a clean copy of aquarium/ (A) and the same with the boat in it (B): python mkpatch.py A B. Files of the boat's own are not in
them; they are copied from here (apply.py)."""
import subprocess,sys
from pathlib import Path
H=Path(__file__).resolve().parent; A,B=map(Path,sys.argv[1:3]); OWN={'SMWake.cpp','SMWake.h','SMWake.usf','SMWakeSample.ush','boat.hlsl','boat_move.hlsl','wash.hlsl','wash_move.hlsl','boat.py','test_boat.py'}
out={'1-plugin.patch':'','2-materials.patch':'','3-world.patch':''}
names=lambda R: {p.relative_to(R) for p in (R/'aquarium').rglob('*') if p.is_file() and '__pycache__' not in p.parts and p.suffix not in ('.rej','.orig')}
for f in sorted(names(A)|names(B)):
    if f.name in OWN and not (A/f).exists(): continue
    if (A/f).exists() and (B/f).exists() and (A/f).read_bytes()==(B/f).read_bytes(): continue
    d=subprocess.run(['diff','-u','--label',f'a/{f}','--label',f'b/{f}',str(A/f),str(B/f)],capture_output=True,text=True).stdout
    out['1-plugin.patch' if 'Plugins' in f.parts else '3-world.patch' if f.parts[1] in ('service','scene') else '2-materials.patch']+=d
for n,t in out.items(): (H/n).write_text(t); print(n,[l[6:] for l in t.splitlines() if l.startswith('+++ b/')])
