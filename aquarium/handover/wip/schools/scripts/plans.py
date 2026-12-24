"""plans.py draws sets kinds: share of draws that find a way on the new reef, and why not"""
import sys,time,collections,numpy as np
import nextreef
from aquarium.service import config
from aquarium.service.world.sim import World
from aquarium.service.world.terrain import Terrain
from aquarium.service.world.streams import KINDS,planning,Route,tightest
STEP=.1
def worth(r,T,W): q=r.p[::4]; return float((4*STEP*W.shows(q,T)/(2.5-q[:,2])).sum())       # metres of it in plain sight, the near ones most
TWO=[{"eye": [-1.736, -0.176, 3.196], "ll": [-4.504, -0.7425, 0.0], "lr": [-1.864, -0.7425, 0.0], "ul": [-4.504, 0.7425, 0.0]},
       {"eye": [1.448, -0.176, 3.196], "ll": [1.864, -0.7425, 0.0], "lr": [4.504, -0.7425, 0.0], "ul": [1.864, 0.7425, 0.0]}]
sets={'one':None,'both':TWO,'l':TWO[:1],'r':TWO[1:]}
if __name__=='__main__':
    N=int(sys.argv[1]); T=Terrain.load(config.built_scene())
    for name in sys.argv[2].split(','):
        w=World('',1,sets[name],terrain=T); rng=np.random.default_rng(3); print('==',name,flush=True)
        for kind in (sys.argv[3].split(',') if len(sys.argv)>3 else KINDS):
            k=KINDS[kind]; mood,ch,_=k.get('pause',(None,0,0)); size=float(w.animals.L[w.cast.slots(k['species'])].max())
            for m in ([mood] if ch==1 else [None,mood] if ch else [None]):
                ok=[];why=collections.Counter();z=[];room=[];bend=[]
                for _ in range(N):
                    g=planning(rng,kind,w.terrain,w.windows,size,m,None,None,False)
                    try:
                        while True: next(g)
                    except StopIteration as d:
                        if isinstance(d.value,Route):
                            ok.append(worth(d.value,w.terrain,w.windows)); room.append(d.value.room); bend.append(tightest(d.value.p)); q=d.value.p; vis=w.windows.shows(q[::4],w.terrain); z+=list(-q[::4][vis,2])
                        else: why[d.value]+=1
                print('%-12s %-6s %3d%% found, worth %s, room %.2f, bend %.2f, seen at z %s; %s'%(kind,m,100*len(ok)/N,np.round(np.percentile(ok,[10,50,90]),1) if ok else None,np.mean(room or [0]),np.median(bend or [0]),np.round(np.percentile(z or [0],[10,50,90]),1),dict(why)),flush=True)
