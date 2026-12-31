import sys, importlib.util
p="/tmp/claude-1000/s/509632751876/scratchpad/school/r4/new/bigtank_jack_swim.py"
sp=importlib.util.spec_from_file_location("aquarium.tools.bigtank_jack_swim",p); JS=importlib.util.module_from_spec(sp); sys.modules[sp.name]=JS; sp.loader.exec_module(JS)
r=lambda g:{k:(round(v,3) if isinstance(v,float) else v) for k,v in g.items() if k in ("speed","hertz","stride","sweep","nose","strouhal","yaw")}
print("now", r(JS.gait(.5,hold=False,seconds=16)),flush=True)
for c in (.8,.7):
    lo,hi=.01,.12
    for _ in range(7):
        mid=(lo*hi)**.5; g=JS.gait(.5,seconds=14,hold=False,set={"calm":c},drag=mid); lo,hi=(mid,hi) if g["speed"]>.5 else (lo,mid)
    print("calm",c,"drag",round((lo*hi)**.5,4), r(g),flush=True)
