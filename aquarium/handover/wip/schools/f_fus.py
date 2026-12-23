import sys; from rec import *; from film import Film; from aquarium.service.world import streams
kind,sd,t0,t1,ch=sys.argv[1],int(sys.argv[2]),float(sys.argv[3]),float(sys.argv[4]),float(sys.argv[5]); mp4=len(sys.argv)>6
if 'pause' in streams.KINDS[kind]: q=streams.KINDS[kind]['pause']; streams.KINDS[kind]['pause']=(q[0],ch,q[2])
w=world(sd); [w.step() for _ in range(60)]; w.event(kind); p=w.passes[0]; f=Film(w,(-7,7,-1.3,3.1,-11,0),kind); f.ids=p.i
for n in range(int(t1*60)):
    w.step()
    if n>=t0*60 and n%4==0: f.shoot()
f.save(f'{kind}{sd}',mp4=mp4)
