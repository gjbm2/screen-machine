"""The two long runs of test_world and test_night on the built reef, naming who touches rock, when and in what state, and who turns
faster than 0.33 rad in a tick.

    SM_DEPLOYMENT=<id> PYTHONPATH=<repo> python touch_and_turn.py ROOT day|night"""
import sys; sys.path.insert(0,sys.argv[1])
import numpy as np
from aquarium.service import protocol as P, config
from aquarium.service.daylight import Day
from aquarium.service.tests.test_daylight import SPEC
from aquarium.service.world.sim import World
from aquarium.service.world import EVENTS
B=np.array([.47,.25,0,-.25,-.45]); w=World(config.built_scene(),11); a=w.animals; night=sys.argv[2]=='night'
ev=["shark","fusiliers","trevally","shark","startle","surgeonfish"] if night else list(EVENTS); secs=170 if night else 25*len(EVENTS)+5
names=[s['name'] for s in w.cast.species]; day=Day(SPEC); hits={}; worst=9; Y=0; HY=0; py=a.yaw.copy(); pa=a.active.copy(); nt=0
for n in range(secs*60):
    if ev and n%(25*60)==60: w.event(ev.pop(0))
    if night: w.set_night(float(day._at("night",(12+24*w.t/secs)%24)))
    w.step(); p=a.pos[:,None]+B[:,None]*(a.L[:,None]*P.heading(a.yaw,a.pitch))[:,None]; D=w.terrain.sample(p)[0]; d=np.where(a.active,D.min(1),9); worst=min(worst,d.min()); nt+=(d<0).sum()
    dy=np.abs((a.yaw-py+np.pi)%(2*np.pi)-np.pi); dy[~(a.active&pa)]=0; Y=max(Y,dy.max()); HY+=(dy>.28).sum(); top=dy.argmax()
    if dy[top]>.33:
        b=a.bends; print('  yaw %.2f'%dy[top],names[w.cast.sp[top]],top,'%.2f'%w.t,'T',b.T[top].round(3),'turn',np.degrees(b.turn[top]).round(),'age',b.age[top].round(3),'later',np.degrees(b.later[top]).round(),'dart',a.dart[top],'mode',w.brain.mode[top])
    py=a.yaw.copy(); pa=a.active.copy()
    for i in np.flatnonzero(d<0):
        hits[i]=hits.get(i,0)+1
        if hits[i]==1: print('%.2f'%w.t,names[w.cast.sp[i]],i,'d',D[i].round(4),'mode',w.brain.mode[i],'st',a.steered[i],'go',a.go[i],'keep',a.keep[i],'roam',a.roam[i],'asleep',a.asleep[i],'room',round(a.room[i],3),'L',round(a.L[i],3),'v',round(a.v[i],2),'turning',round(a.turning[i],2),'pitch',round(a.pitch[i],2),'shelter',round(a.shelter[i],2),flush=True)
print('worst %.4f'%worst,'touching ticks',nt,hits,'yaw max %.2f'%Y,'fish-ticks over .28',HY)
