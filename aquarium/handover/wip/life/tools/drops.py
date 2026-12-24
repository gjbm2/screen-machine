"""drops.py <scene> <seed> <secs> [event@s ...]: every colony's drop: when, how many, the hunter, was it shown in the colony's window, and how it came out"""
import sys,logging,numpy as np; logging.disable(30)
from aquarium.service.views import windows
from aquarium.service.world.sim import World
from aquarium.service.world.brain import DIVE,HIDE,FEED
v=windows(); w=World(sys.argv[1],int(sys.argv[2]),[v['devtest-l'],v['devtest-r']]); f,b,a=w.features,w.brain,w.animals
import copy; from aquarium.service.protocol import heading
panes=[copy.copy(w.windows) for _ in w.windows.sides]
for q,e in zip(panes,w.windows.sides): q.sides=[e]; q._eyes,q._planes=np.array([e[0]]),np.array([e[1]])
def shown(j,h):
    m=f.side[h]; L=a.L[j]; body=a.pos[j]+np.array([.45,.2,-.1,-.4])[:,None]*L*heading(a.yaw[j],a.pitch[j]); return m>=0 and int(panes[m].shows(body,w.terrain).sum())>=1
saw={}
def look():
    for m,q in enumerate(panes):
        k=np.flatnonzero(a.active&(w.school.menace>0)&~w.school.mild)
        if len(k) and any(shown_in(j,q) for j in k[:4]): saw.setdefault(m,[]).append(round(w.t,1))
def shown_in(j,q):
    L=a.L[j]; body=a.pos[j]+np.array([.45,.2,-.1,-.4])[:,None]*L*heading(a.yaw[j],a.pitch[j]); return int(q.shows(body,w.terrain).sum())>=1
drops=[]
def cause(h):          # any hunter near the colony that can be seen in its window
    k=np.flatnonzero(a.active&(w.school.menace>0)); k=k[np.linalg.norm(a.pos[k]-f.c.top[h],axis=1)<3.5]; return any(shown(j,h) for j in k)
nm=np.array([s['name'] for s in w.cast.species])[w.cast.sp]; ev=[(e.split('@')[0],float(e.split('@')[1])) for e in sys.argv[4:] if '@' in e]
if 'sharks' in sys.argv: ev=[('shark',t) for t in range(10,int(sys.argv[3])-60,90)]
par=np.flatnonzero(nm=='parrotfish'); eat={}
st={g:0 for g in f.head_of}; was={}; nearest={}
for n in range(int(sys.argv[3])*60):
    if ev and n>=int(ev[0][1]*60) and n%60==0 and w.event(ev[0][0]): print(round(w.t,1),ev.pop(0)[0],flush=True)
    w.step()
    if n%6: continue
    look()
    if n%30==0:
        for i in par[b.mode[par]==FEED]:
            m=[q for q,p in enumerate(panes) if p.shows(a.pos[i:i+1],w.terrain)[0]]
            if m: eat.setdefault((int(i),m[0]),[]).append(round(w.t))
    for g in f.head_of:
        i=b.groups[g]; h=np.isin(b.mode[i],(DIVE,HIDE)); c=w.school.close[i]; m=int(np.argmin(c))
        if w.passes and np.isfinite(c[m]) and not f.w.school.mild[w.school.hunter[i[m]]]:
            if c[m]<nearest.get(g,(9,))[0]: nearest[g]=(round(float(c[m]),2),round(w.t,1),shown(w.school.hunter[i[m]],f.head_of[g][0]))
        x=h.mean()
        if st[g]==0 and h.sum()>=max(3,0.25*len(i)):
            drops.append((round(w.t,1),nm[i[0]],g,int(f.side[f.head_of[g][0]]))); j=w.school.hunter[i[m]]; st[g]=w.t; was[g]=x
            print(f"{w.t:6.1f} {nm[i[0]]}{g} n{len(i)} window {f.side[f.head_of[g][0]]} goes in: near {nm[j]} {np.linalg.norm(a.pos[j]-f.c.top[f.head_of[g][0]]):.1f} m off at {np.round(a.pos[j],1).tolist()} shown {cause(f.head_of[g][0])} by-pass {f.scared[f.head_of[g][0]]>w.t-2}",flush=True)
        elif st[g]:
            was[g]=max(was[g],x)
            if x<0.1: print(f"{w.t:6.1f}   {nm[i[0]]}{g} out again after {w.t-st[g]:.0f} s, most in {was[g]:.2f}",flush=True); st[g]=0
print('nearest',{f'{nm[b.groups[g][0]]}{g}@{f.side[f.head_of[g][0]]}':q for g,q in nearest.items()}); print(w.programme.history)

for (i,m),t in eat.items(): print('parrotfish',i,'window',m,'bites seen at',[q for k,q in enumerate(t) if k==0 or q!=t[k-1]])

for t,k,g,m in drops:
    q=np.array(saw.get(m,[-99])); after=q[q>=t]; print('DROP',t,k,g,'window',m,'hunter in that picture for',int((np.abs(q-t)<5).sum())/10,'s of the 10 s about it; last before',round(t-q[q<=t].max(),1) if (q<=t).any() else None,'first after',round(after.min()-t,1) if len(after) else None)
