import sys; from chain import *
name=sys.argv[1]; a,b=SC[name]
ideal=np.array(b)+(np.array(a)-np.array(b))*(1-t)**1.5; Li=lin(ideal)@M[0]; e=48
def run(link,frame,out,amp,moving,db,aq=0):
    A=[]
    for f in range(N):
        d=ign(f); y,u,v=toyuv(ideal); A.append((q(y,link,d),q(u,link,d[::2,::2]),q(v,link,-d[::2,::2])))
    A,_=codec(A,link,30,60,1000); R=[]
    for i,f in enumerate(A):
        rgb=torgb(*f); D=ign(i+7) if moving else bay(H,W); D2=D[::2,::2] if moving else bay(H//2,W//2)
        if frame==8: rgb=q(np.clip(rgb,0,255),8,bay(H,W)[...,None])
        y,u,v=toyuv(rgb); y=deband(y) if db else y
        R.append((q(y,out,D*amp),q(u,out,D2*amp),q(v,out,-D2*amp)))
    R,rb=codec(R,out,3.3,30,30); return [np.clip(np.round(torgb(*f)),0,255) for f in R],rb
for lab,arg in (("today",(8,8,8,1,0,1)),("today, moving dither last",(8,8,8,1,1,1)),("today, no deband",(8,8,8,1,0,0)),("16 frame, 10 out, 8-bit-sized dither",(8,16,10,4,0,1)),("same, moving",(8,16,10,4,1,1)),("10 link,16 frame,10 out, 8-bit-sized dither",(10,16,10,4,0,1))):
    fr,rb=run(*arg); fr=np.array(fr[-8:]); m=fr[-1]; L=lin(m)@M[0]; La=(lin(fr)@M[0]).mean(0)
    z=lambda L:((G(L,5)-G(L,40)-G(Li,5)+G(Li,40))/G(Li,40))[e:-e,e:-e]
    c=z(L);ca=z(La); print("%s | %-44s one frame %.2f%% / %.2f%%; mean of 8 %.2f%% / %.2f%%; flicker %.2f; out %.1f Mbit"%(name,lab,100*c.std(),100*np.quantile(abs(c),.999),100*ca.std(),100*np.quantile(abs(ca),.999),fr.std(0).mean(),rb),flush=True)
