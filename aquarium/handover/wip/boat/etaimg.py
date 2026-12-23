import numpy as np; from PIL import Image
o=[]
for f in (300,480,560,640):
    z=np.load('s3/%04d.npz'%f); b=z['b']; e=z['eta'].astype(float); n=384; d=25.6/n; e=np.roll(e,(n//2-int(b[10]%25.6/d),n//2-int(b[9]%25.6/d)),(0,1)); q=z['calm'].astype(float); q=np.roll(q,(n//2-int(b[10]%25.6/d),n//2-int(b[9]%25.6/d)),(0,1))
    o.append(np.vstack([np.clip(e.T/0.08*127+128,0,255),q.T*255])); print(f,'boat y-mid',b[1]-b[10],'p99.5 |eta|',np.percentile(abs(e),99.5),'rms',e.std())
Image.fromarray(np.uint8(np.hstack(o))).save('../eta.png')
