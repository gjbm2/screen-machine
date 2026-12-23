# 2D cross-section ray trace: eye in air inside a cylindrical acrylic shell with water outside.
import numpy as np
na,np_,nw=1.0,1.49,1.34
def refr(d,n,r):
    c=-d@n; 
    if c<0: n=-n;c=-c
    k=1-r*r*(1-c*c)
    return None if k<0 else r*d+(r*c-np.sqrt(k))*n
def hit(p,d,R):
    b=p@d; c=p@p-R*R; return p+d*(-b+np.sqrt(b*b-c))
def out(e,a,R,t):
    d=np.array([np.sin(a),np.cos(a)]); p=hit(e,d,R); d=refr(d,-p/R,na/np_); q=hit(p,d,R+t); d=refr(d,-q/(R+t),np_/nw); return q,d
def dist_pt(e,a,R,t,D):   # point at radial distance D from the shell outside
    q,d=out(e,a,R,t); return hit(q,d,R+t+D)
R,t=1.4,0.10
for e0 in [(0,0),(0,-0.0),(0,0.3),(0.4,0.3),(0.9,0.3)]:
    e=np.array(e0,float); print('eye',e0)
    for D in (0.3,1,2,4,8):
        row=[]
        for deg in (0,30,60,80,-40):
            a=np.radians(deg); h=1e-4
            p,q=dist_pt(e,a-h,R,t,D),dist_pt(e,a+h,R,t,D)
            c=dist_pt(e,a,R,t,D); true=2*np.arctan2(np.linalg.norm(p-q)/2* abs((lambda u,w:u[0]*w[1]-u[1]*w[0])((q-p)/np.linalg.norm(q-p),(c-e)/np.linalg.norm(c-e))),np.linalg.norm(c-e))
            tang=2*h/true          # apparent / true angular size across the tunnel
            row.append('%.2f'%tang)
        print('  D',D,'transverse mag at 0/30/60/80/-40 deg:',row)
# along the axis (flat interface to first order): apparent size for eye at distance s from the shell
print('axial: mag = L/(s + t/1.49 + D/1.34), L=s+t+D')
for D in (0.3,1,2,4,8):
    s=1.4; print(D, round((s+t+D)/(s+t/1.49+D/1.34),2), 'flat window, eye 2.5m:', round((2.5+D)/(2.5+D/1.34),2))
