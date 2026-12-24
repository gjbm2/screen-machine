# draws dump.js's moments side on, with a still camera: strip.py IN.f32 OUT.jpg
import sys,numpy as np; from PIL import Image; from draw import *
P=np.fromfile(sys.argv[1],np.float32).astype(float).reshape(15,-1,3); W=H=440; c=P[:,:NB].mean(1).mean(0); eye=np.array([c[0],c[1]-6.5,c[2]-.75]); f=1.5; T=[]
class A: pass
for X in P:
    a=A(); a.X=X; a.size=1.; a.lum=.8; I=draw([a],W,H,eye,f,6.5)
    F=X[NB+NA*NL*NW:]
    if len(F):
        from PIL import ImageDraw
        im=Image.new('F',(W,H)); d=ImageDraw.Draw(im); q=cam(np.concatenate([X[:NB].reshape(NM,NR,3)[:,-1:],F.reshape(NM,-1,3)],1),eye,f,W,H).reshape(NM,-1,3)
        for s in q: d.line([tuple(x[:2]) for x in s],fill=.35)
        I=I+np.array(im)
    T.append(finish(I))
Image.fromarray(np.vstack([np.hstack(T[i:i+5]) for i in (0,5,10)])).save(sys.argv[2],quality=88)
