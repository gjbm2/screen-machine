import json,struct,sys,numpy as np
A='/mnt/c/Users/Greg/sm-aquarium/assets/'
idx=json.load(open(A+'corals/index.json'))
def verts(f):
    b=open(A+f,'rb').read(); n=struct.unpack('<I',b[12:16])[0]; js=json.loads(b[20:20+n]); bin=b[28+n:]; out=[]
    for m in js['meshes']:
        for p in m['primitives']:
            a=js['accessors'][p['attributes']['POSITION']]; v=js['bufferViews'][a['bufferView']]
            o=v.get('byteOffset',0)+a.get('byteOffset',0); st=v.get('byteStride',12)
            if a['componentType']!=5126: return None
            out.append(np.ndarray((a['count'],3),'<f4',bin,o,(st,4)))
    return np.concatenate(out)
for name,e in idx.items():
    if e['kind'] not in ('massive','brain','encrusting','table','plate','bushy','pocillopora','staghorn'): continue
    v=verts(e['file'])
    if v is None: print(name,'compressed'); continue
    R,H=e['radius_m'],e['height_m']; y=v[:,1]/H; r=np.hypot(v[:,0],v[:,2])/R
    print(f"{name:15s} R{R:.2f} H{H:.2f} r90 by fifth",[round(float(np.quantile(r[(y>=a)&(y<a+.2)],.90)),2) if ((y>=a)&(y<a+.2)).sum()>5 else None for a in (0,.2,.4,.6,.8)],'y at rim',np.round(np.quantile(y[r>.7],[.05,.5,.95]),2) if (r>.7).any() else '')
