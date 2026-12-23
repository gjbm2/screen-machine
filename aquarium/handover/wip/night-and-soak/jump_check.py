"""What a slider jump sends, how fast the caustic pattern slides over the sand meanwhile, and the light by hour."""
import sys; sys.path.insert(0,str(__import__("pathlib").Path(__file__).resolve().parents[4]))
import numpy as np, smconfig
from aquarium.service import config
from aquarium.service.daylight import *
SP=smconfig.read_data(config.SCENE_DIR/"day.yaml")
def run(seq):
    d=Day(SP); d.follow(seq[0]); d.step(0,at_once=True); cur={k:np.array(v,float) for k,v in d.sent.items()}; ramps={}
    d.follow(seq[1]); t=1.0
    print("---",seq)
    prev=None
    foot=None
    for n in range(int(9*60)):
        t=1+n/60
        if n%15==0:
            r=d.step(t)
            if r: print(f" t={t-1:.2f} hour->{d.hour:.1f} sets {len(r)}")
            for k,v in r.items():
                to=np.array(v,float); 
                ramps[k]=(cur[k].copy(),to,t)
        for k,(a,b,s) in ramps.items(): cur[k]=a+(b-a)*min(1,(t-s)/2)
        s=cur["sun.dir"]/np.linalg.norm(cur["sun.dir"]); f=np.array([s[0],s[2]])*3/s[1]
        if foot is not None and n%20==0:
            sp=np.linalg.norm(f-foot)*60; lum=cur["sun.intensity"]/28.9027
            tot=2**cur["exposure.bias"]
            if sp>0.05: print(f"   t={t-1:4.2f} sun x{float(lum):.2f} sky x{float(cur['sky.intensity'])/.65:.2f} exp {float(cur['exposure.bias']):+.2f} caustic x{float(cur['mpc.Caustics']):.2f} pattern slides {sp:.2f} m/s  az {np.degrees(np.arctan2(s[0],-s[2])):.0f} el {np.degrees(np.arcsin(s[1])):.0f}")
        foot=f
for q in [(0.7,0.0),(0.45,0.0),(0.45,0.1),(0.0,0.7),(1.0,0.0)]: run(q)
d=Day(SP)
print("hour sun*exp sky*exp"); 
for h in [12,15,16.5,17.8,18.2,18.6,19,19.6,20.6,0,4.6,5.4,6.2,9]:
    l=d.light(h); e=2**l["exposure.bias"]; print(h, round(l["sun.intensity"]/28.9027*e,3), round(l["sky.intensity"]/.65*e,3))
