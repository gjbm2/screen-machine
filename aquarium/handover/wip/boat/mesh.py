"""The boat as a real mesh: a 5.6 m clinker-built inshore boat. Its own axes: s forward, r right, z up, metres; 0 = middle, on the waterline.
The waterline and the underwater shape are hull.py's (the water was simulated with them); planks lie on the outside of it.
mesh.py writes boat.npz (all parts with what the paint needs). paint.py makes the textures, glb.py the file for Unreal. Our own work, no licence needed."""
import numpy as np
import hull
rng=np.random.default_rng(11)
P=dict(shell=0,keel=1,rudder=2,prop=3,metal=4,weed=5,zinc=6,deck=7)
parts=[]            # dicts v f n uv mat a (strake+v or along), sway
def add(v,f,mat,uv,a=None,sway=None,n=None):
    v=np.asarray(v,float);f=np.asarray(f,int)
    if n is None:
        fn=np.cross(v[f[:,1]]-v[f[:,0]],v[f[:,2]]-v[f[:,0]]); n=np.zeros_like(v)
        for k in range(3): np.add.at(n,f[:,k],fn)
        n/=np.linalg.norm(n,axis=1)[:,None]+1e-12
    parts.append(dict(v=v,f=f,n=n,mat=np.full(len(v),P[mat]),uv=np.asarray(uv,float),a=np.zeros((len(v),2)) if a is None else np.asarray(a,float),sway=np.zeros(len(v)) if sway is None else np.asarray(sway,float)))
def grid(nu,nv,flip=False):
    i,j=np.meshgrid(np.arange(nu-1),np.arange(nv-1),indexing='ij'); a=(i*nv+j).ravel();b=a+nv;c=b+1;d=a+1
    f=np.r_[np.c_[a,b,c],np.c_[a,c,d]]; return f[:,::-1] if flip else f
# ---- atlas, 4096 x 2048, in pixels: x0 y0 w h
AT=dict(R=(0,0,4096,830),L=(0,830,4096,830),keelR=(0,1664,2700,120),keelL=(0,1788,2700,120),trans=(2720,1664,420,380),rud=(3150,1664,440,380),prop=(3600,1664,240,240),misc=(3850,1664,240,380),keelB=(0,1912,2700,60),bilge=(0,1976,2700,64))
def at(name,u,v):
    x,y,w,h=AT[name]; return np.c_[(x+3+np.clip(np.ravel(u),0,1)*(w-6))/4096,(y+3+np.clip(np.ravel(v),0,1)*(h-6))/2048]
# ---- the shell's section at a station
NS=12
def sheer(s): return 0.40+0.26*((s+0.6)/3.4)**2
def section(s):
    b=max(hull.halfbeam(min(max(s,-2.7999),2.7985)),0.012); d=hull.draught(min(max(s,-2.7999),2.7985)); q=np.linspace(0,1,160)**0.7
    r=q*b; z=-d*(1-q**2.3)**0.62; t=np.linspace(0,1,50)[1:]*sheer(s); u=max((s+2.8)/5.6,0)
    R=np.r_[r,b*(1+0.12*t)+0.10*t*u**5]; Z=np.r_[z,t]; k=np.r_[True,np.hypot(np.diff(R),np.diff(Z))>1e-5]; return R[k],Z[k]
def on(s,g):
    """Points and outward normals of the bare hull at girth fractions g."""
    R,Z=section(s); L=np.r_[0,np.cumsum(np.hypot(np.diff(R),np.diff(Z)))]; l=np.asarray(g)*L[-1]; r=np.interp(l,L,R);z=np.interp(l,L,Z); e=0.012
    tr=np.interp(l+e,L,R)-np.interp(l-e,L,R);tz=np.interp(l+e,L,Z)-np.interp(l-e,L,Z);h=np.hypot(tr,tz)+1e-9; return r,z,tz/h,-tr/h
ST=np.r_[np.linspace(-2.80,2.2,150),2.8-0.6*np.linspace(1,0,46)[1:]**1.35]; M=5; V_=np.linspace(0,1,M)
wob=rng.normal(size=(2,NS,8)); 
for side,sg in (('R',1),('L',-1)):
    G=np.zeros((len(ST),NS,M,3))
    for i,s in enumerate(ST):
        g=((np.arange(NS)[:,None]+V_[None])/NS); r,z,nr,nz=on(s,g.ravel()); lap=0.017*np.clip((2.8-s)/0.45,0.12,1)*np.clip((s+2.8)/0.25,0.35,1); lap=np.repeat([lap],NS*M)
        lap*=np.where(z<0.12,1,0.8); v=np.tile(V_,NS); k=np.repeat(np.arange(NS),M)
        fair=sum(wob[int(sg<0)][k,m]*np.sin((m+1.3)*0.9*s+m*2.1+k) for m in range(8))*0.0006
        o=lap*(1-v)+0.003*np.sin(np.pi*v)*(lap/0.017)+fair+0.001; rake=np.where(z>0,z*0.16*max((s+2.8)/5.6,0)**6,0)
        G[i]=np.stack([s+rake,sg*np.maximum(r+nr*o,0.004),z+nz*o],-1).reshape(NS,M,3)
    u=np.repeat((ST+2.85)/5.8,M)
    for k in range(NS):
        v=G[:,k].reshape(-1,3); gg=np.tile((k+V_)/NS,len(ST)); add(v,grid(len(ST),M,sg>0),'shell',at(side,u,gg),np.c_[gg*NS,np.repeat(ST,M)])
        if k:       # the lower edge of this plank, standing proud of the one below
            e=np.stack([G[:,k-1,-1]*1.0,G[:,k,0]],1).reshape(-1,3); gg=np.tile([(k-0.01)/NS,(k+0.02)/NS],len(ST)); add(e,grid(len(ST),2,sg>0),'shell',at(side,np.repeat((ST+2.85)/5.8,2),gg),np.c_[np.full(len(e),k+0.02),np.repeat(ST,2)])
    if sg>0: GR=G
    else: GL=G
# transom, and a lid so that the boat throws a whole shadow
a,b=GR[0].reshape(-1,3),GL[0].reshape(-1,3); v=np.stack([a,(a+b)/2,b],1).reshape(-1,3); v[:,0]-=0.004; h=(v[:,2]+0.12)/0.75; add(v,grid(len(a),3,False),'shell',at('trans',v[:,1]/1.4+0.5,h),np.c_[h*5+20,v[:,1]])
a,b=GR[:,-1,-1],GL[:,-1,-1]; add(np.stack([a,b],1).reshape(-1,3)-(0,0,0.02),grid(len(a),2,True),'deck',at('misc',np.full(len(a)*2,.5),np.full(len(a)*2,.95)))
# ---- lofts: closed loops one after another
SIDE=[None]
def loft(loops,mat,uv,a=None,caps=True):
    def tri_uv(P):          # which side a triangle belongs to is one answer for all of it
        P=P.reshape(-1,3,3); SIDE[0]=np.repeat((P[...,1].mean(1)>=0)[:,None],3,1); o=uv(P); SIDE[0]=None; return np.asarray(o).reshape(-1,2)
    L=np.asarray(loops,float); n,m=L.shape[:2]; L=np.concatenate([L,L[:,:1]],1); f=grid(n,m+1)
    c=L[:,:-1].mean(1).mean(0); fn=np.cross(L.reshape(-1,3)[f[:,1]]-L.reshape(-1,3)[f[:,0]],L.reshape(-1,3)[f[:,2]]-L.reshape(-1,3)[f[:,0]])
    mid=L[:,:-1].mean(1); w=(L.reshape(-1,3)[f].mean(1)-mid[np.minimum(f[:,0]//(m+1),n-1)]); 
    if (fn*w).sum()<0: f=f[:,::-1]
    A=None if a is None else a(L)
    # hard edges where the loop turns: flat shading by splitting
    F=f; V=L.reshape(-1,3); vv=V[F].reshape(-1,3); ff=np.arange(len(vv)).reshape(-1,3); fn=np.cross(vv[1::3]-vv[::3],vv[2::3]-vv[::3]); nn=np.repeat(fn/(np.linalg.norm(fn,axis=1)[:,None]+1e-12),3,0)
    sm={}                                        # smooth again between faces that meet at under 40 degrees
    key=np.round(vv,5); _,inv=np.unique(key,axis=0,return_inverse=True); inv=inv.ravel(); order=np.argsort(inv); st=np.r_[0,np.flatnonzero(np.diff(inv[order]))+1,len(inv)]; out=nn.copy(); area=np.repeat(np.linalg.norm(fn,axis=1),3)
    for i in range(len(st)-1):
        q=order[st[i]:st[i+1]]; D=nn[q]@nn[q].T>0.77; t=(D[...,None]*(nn[q]*area[q,None])[None]).sum(1); out[q]=t/(np.linalg.norm(t,axis=1)[:,None]+1e-12)
    add(vv,ff,mat,tri_uv(vv),None if A is None else A.reshape(-1,2)[F].reshape(-1,2),n=out)
    if caps:
        for i,s in ((0,1),(n-1,-1)):
            l=L[i,:-1]; k=len(l); v=np.vstack([l,l.mean(0)]); q=np.array([(j,(j+1)%k,k) for j in range(k)]); nrm=np.cross(v[q[:,1]]-v[q[:,0]],v[q[:,2]]-v[q[:,0]]).sum(0); out_=L[i,:-1].mean(0)-L[1 if i==0 else n-2,:-1].mean(0)
            if nrm@out_<0: q=q[:,::-1]
            v=v[q].reshape(-1,3); add(v,np.arange(len(v)).reshape(-1,3),mat,tri_uv(v))
def bar(pt,inn,wid,hgt,bev=0.012):
    """A loop: a bar's section. pt its outer middle, inn the way in (in the plane of the keel), wid across, hgt deep."""
    pt,inn=np.asarray(pt,float),np.asarray(inn,float); inn=inn/np.linalg.norm(inn); w=wid/2; bv=min(bev,w*0.6); x=np.array([-w+bv,w-bv,w,w,-w,-w]); y=np.array([0,0,bv,hgt,hgt,bv]); return np.stack([pt[0]+inn[0]*y,x,pt[1]+inn[1]*y],-1)
def keeluv(L):
    s,r,z=L[...,0],L[...,1],L[...,2]; u=(s+3.2)/6.4; v=np.clip((z+0.66)/0.75,0,1); n=np.where(r>=0,0,1); sd=(r>=0) if SIDE[0] is None else SIDE[0]; o=np.where(sd[...,None],at('keelR',u,v).reshape(L.shape[:-1]+(2,)),at('keelL',u,v).reshape(L.shape[:-1]+(2,))); return o
loops=[]
for s in np.linspace(-2.52,2.25,60):
    k=0.30+0.30*(2.3-s)/4.85+0.004*np.sin(s*7)+0.003*np.sin(s*17); loops.append(bar((s,-k),(0,1),0.075,k-hull.draught(s)+0.05))
p0,p1,p2,p3=np.array((2.25,-0.303)),np.array((2.62,-0.285)),np.array((2.84,-0.17)),np.array((2.875,0.02))
for t in np.linspace(0,1,22)[1:]:
    p=(1-t)**3*p0+3*(1-t)**2*t*p1+3*(1-t)*t*t*p2+t**3*p3; d=3*(1-t)**2*(p1-p0)+6*(1-t)*t*(p2-p1)+3*t*t*(p3-p2); inn=np.array((-d[1],d[0])); loops.append(bar(p,inn,0.075-0.027*t,0.13+0.10*np.sin(np.pi*t),0.014))
for t in np.linspace(0,1,8)[1:]: loops.append(bar((2.875+0.13*t,0.02+0.68*t),(-1,0.19),0.048,0.13,0.014))
loft(loops,'keel',keeluv)
box=lambda s0,s1,z0,z1,w,n=6:[bar((s,z0),(0,1),w,z1-z0,0.008) for s in np.linspace(s0,s1,n)]
loft([bar((-2.824,z),(1,0),0.070,0.073,0.012) for z in np.linspace(-0.625,0.45,24)],'keel',keeluv)       # sternpost: into the rudder's edge, or a slit of bright water shows between them
loft(box(-2.76,-2.50,-0.625,-0.578,0.066),'keel',keeluv)                                                # the heel under the propeller
loft([bar((s,-0.15-0.9*max(0,s+2.66)**1.0+0.0),(0,1),0.070,0.10,0.010) for s in np.linspace(-2.77,-2.50,8)],'keel',keeluv)
ring=lambda s,R,z=-0.37,n=14:np.stack([np.full(n,s),R*np.cos(np.arange(n)*2*np.pi/n),z+R*np.sin(np.arange(n)*2*np.pi/n)],-1)
misc=lambda x,y:(lambda L:at('misc',x-.12+(L[...,0]*2.7%.24),y-.09+((L[...,2]+L[...,1])*2.3%.18)).reshape(L.shape[:-1]+(2,)))       # paint.py fills this tile by hand
loft([ring(-2.30,0.036),ring(-2.44,0.050),ring(-2.53,0.052),ring(-2.60,0.044),ring(-2.612,0.032)],'keel',keeluv)
loft([ring(-2.61,0.016),ring(-2.66,0.016)],'metal',misc(.2,.2))
# rudder: sections up its height
RZ=np.linspace(-0.60,0.34,34); lo=-2.812; chord=lambda z:np.interp(z,[-.60,-.57,-.45,-.28,-.08,.05,.18,.34],[.24,.30,.345,.345,.29,.22,.185,.18]); F_=np.array([(0,.36),(.04,.5),(.25,.5),(.6,.40),(.93,.20),(1,.10)])
def rsec(z):
    c=chord(z); t=0.046; x=np.r_[F_[:,0],F_[::-1,0]]; y=np.r_[F_[:,1],-F_[::-1,1]]*t; return np.stack([lo-x*c,y,np.full(len(x),z)],-1)
ruv=lambda L:np.where(((L[...,1]>=0) if SIDE[0] is None else SIDE[0])[...,None],at('rud',(L[...,0]+3.18)/0.76,(L[...,2]+0.62)/0.98).reshape(L.shape[:-1]+(2,)),at('rud',0.5+(L[...,0]+3.18)/0.76,(L[...,2]+0.62)/0.98).reshape(L.shape[:-1]+(2,)))
def turned(L,deg=5.0):
    a=np.radians(deg);L=np.array(L);x=L[...,0]-lo;y=L[...,1];o=L.copy();o[...,0]=lo+x*np.cos(a)-y*np.sin(a);o[...,1]=x*np.sin(a)+y*np.cos(a);return o
q0=len(parts); loft([rsec(z) for z in RZ],'rudder',ruv)
for z in (-0.50,-0.02):
    for y in (1,-1): loft([np.array([(s,y*.024,z-.018),(s,y*.031,z-.016),(s,y*.031,z+.016),(s,y*.024,z+.018)]) for s in (lo+0.0,lo-0.10,lo-0.19)],'metal',misc(.2,.5))
for p in parts[q0:]:
    p['v']=turned(p['v']); n=p['n'];p['n']=turned(n+(lo,0,0))-(lo,0,0)
for z in (-0.50,-0.02):
    for y in (1,-1): loft([np.array([(s,y*.034,z-.016),(s,y*.042,z-.014),(s,y*.042,z+.014),(s,y*.034,z+.016)]) for s in (lo+0.01,lo+0.09,lo+0.16)],'metal',misc(.2,.5))
    loft([ring2 for ring2 in [np.stack([lo+0.004+.017*np.cos(np.arange(8)*np.pi/4),.017*np.sin(np.arange(8)*np.pi/4),np.full(8,zz)],-1) for zz in (z-.045,z+.045)]],'metal',misc(.2,.5))
# bilge rubbing strips, and the zinc
for sg in (1,-1):
    lp=[]
    for s in np.linspace(-1.35,1.25,34):
        r,z,nr,nz=on(s,[0.415]); e=min(1,(s+1.36)/.12,(1.26-s)/.12)*0.030+0.004; c=np.array((r[0]+nr[0]*.004,z[0]+nz[0]*.004)); n=np.array((nr[0],nz[0])); t=np.array((-n[1],n[0])); w=.017
        pts=[c-t*w*1.2,c-t*w+n*e,c+t*w+n*e,c+t*w*1.2]; lp.append([(s,sg*a,b) for a,b in pts])
    loft(lp,'keel',lambda L:at('bilge',(L[...,0]+3.2)/6.4,np.full(L.shape[:-1],.25 if sg>0 else .75)).reshape(L.shape[:-1]+(2,)))
    loft([[(s,sg*(.037),z) for z in (-.47-h,-.47+h)]+[(s,sg*(.037+t),z) for z in (-.47+h*.7,-.47-h*.7)] for s,h,t in ((-2.42,.012,.004),(-2.38,.030,.020),(-2.27,.030,.022),(-2.22,.012,.004))],'zinc',misc(.7,.2))
# ---- the propeller about its own axis (s along the shaft from its middle)
q1=len(parts)
r0=lambda s,R:ring(s,R,0.0)
loft([r0(.036,.030),r0(.026,.038),r0(-.020,.036),r0(-.045,.026),r0(-.066,.018),r0(-.080,.006)],'prop',lambda L:at('prop',np.full(L.shape[:-1],.5),np.full(L.shape[:-1],.03)).reshape(L.shape[:-1]+(2,)))
for b in range(3):
    nr,nc=15,11; rho=np.linspace(.033,.190,nr); f=(rho-.033)/.157; c=.175*np.sqrt(np.clip(1-((f-.55)/.62)**2,0,1))*np.where(f<.55,1,1)*np.clip((1-f)/.10,0.12,1)**.5; x=np.linspace(-.5,.5,nc)
    for face in (1,-1):
        R=rho[:,None]; X=x[None]*c[:,None]; ph=np.arctan2(.20,2*np.pi*R); th=X*np.cos(ph)/R-0.35*f[:,None]**2+b*2*np.pi/3; ax=X*np.sin(ph)+face*(.007-.0045*f[:,None])*np.sqrt(np.clip(1-(2*x[None])**2,0,1))-.012*f[:,None]
        v=np.stack([ax,R*np.cos(th),R*np.sin(th)],-1).reshape(-1,3); add(v,grid(nr,nc,face<0),'prop',at('prop',np.tile(x+.5,nr)*.9+.05,np.repeat(f,nc)*.9+.08),np.c_[np.repeat(f,nc),np.tile(x,nr)])
for p in parts[q1:]: p['prop']=1
# ---- weed: ribbons that grow in patches, thickest just under the waterline
from paint import fbm
root=[];
def grow(p,n,L,m): root.append((p,n,L,m))
for sg,G in ((1,GR),(-1,GL)):
    N_=16000; s=rng.uniform(-2.78,2.72,N_); z=-np.abs(rng.normal(0.0,0.075,N_))+0.012; lapk=rng.integers(3,8,N_); low=rng.random(N_)<0.22
    pat=fbm(np.c_[s*1.5+3*sg,np.zeros(N_)+sg*5,z*1.5],3); keep=rng.random(N_)<np.clip((pat-0.40)*3.4,0.03,1)*np.where(low,0.5,1)*np.where(s<-1.8,1.0,0.75)
    for i in np.flatnonzero(keep)[:2600]:
        g_=np.linspace(0.2,0.8,60); r_,z_,a_,b_=on(s[i],g_)
        j=np.argmin(abs(z_-z[i])) if not low[i] else np.argmin(abs(g_-lapk[i]/NS))
        L=np.exp(rng.normal(np.log(0.030),0.45))*(0.6+1.0*max(pat[i]-.35,0)*2)*(0.6 if low[i] else 1); grow(np.array((s[i],sg*(r_[j]+a_[j]*.010),z_[j]+b_[j]*.010)),np.array((0,sg*a_[j],b_[j])),min(L,.085),0)
for i in range(700):     # rudder's edge, sternpost and the keel's foot
    k=rng.random()
    if k<.45: z=-.6+.62*rng.random()**1; p=np.array((lo-chord(z)*(1.0 if rng.random()<.6 else rng.random()),rng.choice((-1,1))*.012,z)); p=turned(p); n=np.array((-.8,rng.normal(0,.6),0))
    elif k<.6: p=np.array((-2.80+.05*rng.random(),rng.choice((-1,1))*.035,-.6+.55*rng.random())); n=np.array((0,np.sign(p[1]),0))
    else:
        s=rng.choice((-2.31,-1.62,-1.5,-.74,.33,.41,1.27,1.9))+rng.normal(0,.09)
        if rng.random()<.35: continue
        p=np.array((s,rng.uniform(-.03,.03),-(0.30+0.30*(2.3-s)/4.85))); n=np.array((0,p[1]*10,-1))
    grow(p,n/np.linalg.norm(n),min(np.exp(rng.normal(np.log(.024),.6)),.09),1)
vv=[];ff=[];uu=[];aa=[];sw=[];nn=[]
for p,n,L,m in root:
    d=n*.75+np.array((-.25,0,-.45))+rng.normal(0,.35,3); d/=np.linalg.norm(d); d2=d*.5+np.array((-.35,0,-.7))+rng.normal(0,.25,3); d2/=np.linalg.norm(d2); w=np.cross(d,rng.normal(size=3)); w/=np.linalg.norm(w); wd=rng.uniform(.0018,.0042)
    k=len(vv)*6; vv.append(np.array([p-w*wd,p+w*wd,p+d*L*.5-w*wd*.9,p+d*L*.5+w*wd*.9,p+d*L*.5+d2*L*.5-w*wd*.2,p+d*L*.5+d2*L*.5+w*wd*.2])); ff+=[(k,k+1,k+3),(k,k+3,k+2),(k+2,k+3,k+5),(k+2,k+5,k+4)]; c=rng.random(); uu.append(at('misc',np.full(6,.05+.9*c),np.array([.62,.62,.72,.72,.82,.82]))); aa.append(np.c_[np.full(6,c),(0,0,.5,.5,1,1)]); sw.append(L*np.array((0,0,.5,.5,1,1.))); nn.append(np.repeat(n[None],6,0))
add(np.vstack(vv),ff,'weed',np.vstack(uu),np.vstack(aa),np.concatenate(sw),np.vstack(nn))
def joined(ps):
    o={};k=0;F=[]
    for p in ps: F.append(p['f']+k);k+=len(p['v'])
    for n in ('v','n','uv','mat','a','sway'): o[n]=np.concatenate([p[n] for p in ps])
    o['f']=np.vstack(F); return o
if __name__=='__main__':
    for p in parts:
        if p['mat'][0]==0 and 'x' not in p:
            c=p['v'].mean(0); o=np.array((-1,0,0)) if np.ptp(p['v'][:,0])<.01 else np.array((0,c[1],c[2]-.25)); 
            if (p['n']@o).mean()<0: p['f']=p['f'][:,::-1];p['n']=-p['n']
    A=joined([p for p in parts if 'prop' not in p]);Bp=joined([p for p in parts if 'prop' in p]); np.savez('boat.npz',**{'h_'+k:v for k,v in A.items()},**{'p_'+k:v for k,v in Bp.items()}); print('hull',len(A['v']),'vertices',len(A['f']),'triangles, weed ribbons',len(root),'; propeller',len(Bp['f']))
