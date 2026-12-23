import json,sys,math,numpy as np
sys.path.insert(0,'/home/gjbm2/dev/screen-machine')
from pathlib import Path
from aquarium.service.views import windows
from aquarium.service.world.window import Windows
from aquarium.service.world.terrain import Terrain
S=Path(sys.argv[1]); idx={v['file']:v for v in json.load(open('/mnt/c/Users/Greg/sm-aquarium/assets/corals/index.json')).values()}
r=json.load(open(S/'reef.json')); T=Terrain.load(S)
w=windows()
for name in ('devtest-l','devtest-r'):
    v=w[name]; W=Windows([v]); e=np.array(v['eye']); ll=np.array(v['ll']); lr=np.array(v['lr'])
    rows=[]
    for o in r['objects']:
        if o['role']!='coral' or o['asset'] not in idx: continue
        u=o['unreal']; X,Y,Z=np.array(u['location_cm'])/100; p=np.array([Y,Z,-X]); a=idx[o['asset']]
        R=a['radius_m']*u['scale']; H=a['height_m']*u['scale']
        rows.append((o['kind'],p,R,H))
    P=np.array([q[1]+[0,q[3],0] for q in rows]); see=W.shows(P+[0,.12,0],T)
    d=np.linalg.norm(P-e,axis=1)
    k=[i for i in np.flatnonzero(see) if rows[i][2]>.14]
    k.sort(key=lambda i:-rows[i][2]/d[i])
    print(name,len(k),'big heads seen of',see.sum())
    for i in k[:28]:
        q=rows[i]; hit=e+(P[i]-e)*(e[2]/(e[2]-P[i][2])); uu=(hit[0]-ll[0])/(lr[0]-ll[0]); vv=(hit[1]-v['ll'][1])/(v['ul'][1]-v['ll'][1])
        print(f"{q[0]:12s} top {np.round(P[i],2)} R{q[2]:.2f} H{q[3]:.2f} screen {uu:.2f},{vv:.2f} width% {100*2*q[2]*e[2]/(e[2]-P[i][2])/(lr[0]-ll[0]):.0f}")
