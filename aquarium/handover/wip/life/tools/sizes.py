"""a scene folder with at, up, radius and height on every coral, as layout.py will write them: sizes.py <scene> <out>"""
import json,sys,shutil,math,numpy as np
from pathlib import Path
src,out=map(Path,sys.argv[1:3]); out.mkdir(exist_ok=True,parents=True)
idx={v['file']:v for v in json.load(open('/mnt/c/Users/Greg/sm-aquarium/assets/corals/index.json')).values()}
r=json.load(open(src/'reef.json')); n=0
for o in r['objects']:
    if o['role']=='coral' and o['asset'] in idx and 'radius' not in o:
        a,u=idx[o['asset']],o['unreal']; s=u['scale']; X,Y,Z=np.array(u['location_cm'])/100
        ro,p,y=(math.radians(u['rotator_deg'][k]) for k in ('roll','pitch','yaw')); sr,cr,sp,cp,sy,cy=math.sin(ro),math.cos(ro),math.sin(p),math.cos(p),math.sin(y),math.cos(y)
        U=(-(cr*sp*cy+sr*sy),cy*sr-cr*sp*sy,cr*cp)
        o.update(at=[round(float(v),4) for v in (Y,Z,-X)],up=[round(float(v),4) for v in (U[1],U[2],-U[0])],radius=round(a['radius_m']*s,4),height=round(a['height_m']*s,4)); n+=1
json.dump(r,open(out/'reef.json','w'),separators=(',',':')); shutil.copy(src/'reef_sdf.npz',out); print(n,'corals sized')
