"""Put the boat into a copy of the tree (default) or the working tree, for whoever does the round. It builds and runs in a project of its own (PLAN.md).

    python apply.py --to DIR        # a copy of aquarium/ is made in DIR and patched there: what to build from while it is not decided
    python apply.py --working-tree  # the real one; on the lead's word only
    ... --part engine | world       # the plug-in, materials and tools, or the world's part: the world's goes in last, just before the service starts again, because
                                    # the kept worlds are known by the source files (world/saved.py) and a service still running the old code would read new ones"""
import argparse, shutil, subprocess, sys
from pathlib import Path
H=Path(__file__).resolve().parent; REPO=H.parents[4]
ap=argparse.ArgumentParser(); g=ap.add_mutually_exclusive_group(required=True); g.add_argument('--to',type=Path); g.add_argument('--working-tree',action='store_true'); ap.add_argument('--part',choices=('engine','world')); a=ap.parse_args()
if a.to:
    for d in ('unreal','service','scene','tools'): shutil.copytree(REPO/'aquarium'/d,a.to/'aquarium'/d,ignore=shutil.ignore_patterns('__pycache__','Binaries','Intermediate'))
    shutil.copy(REPO/'aquarium/__init__.py',a.to/'aquarium/__init__.py') if (REPO/'aquarium/__init__.py').exists() else None
R=a.to or REPO; P=[p for p in ('1-plugin.patch','2-materials.patch','3-world.patch') if a.part in (None,'world' if p[0]=='3' else 'engine')]
for p in P:
    if subprocess.run(['patch','-p1','--dry-run','-s','-f','-i',str(H/p)],cwd=R).returncode: sys.exit(p+' does not fit: nothing was changed')
for p in P: subprocess.run(['patch','-p1','-s','-f','--no-backup-if-mismatch','-i',str(H/p)],cwd=R,check=True)
A=R/'aquarium'; pl=A/'unreal/Plugins/SMAquarium'
if a.part!='world':
    for f in (H/'plugin/Source').iterdir(): shutil.copy(f,pl/'Source/SMAquarium/Private'/f.name)
    for f in (H/'plugin/Shaders').iterdir(): shutil.copy(f,pl/'Shaders/Private'/f.name)
    for f in (H/'shaders').iterdir(): shutil.copy(f,A/'unreal/Shaders'/f.name)
if a.part!='engine': shutil.copy(H/'world/boat.py',A/'service/world/boat.py'); shutil.copy(H/'world/test_boat.py',A/'service/tests/test_boat.py')
print('in',R)
