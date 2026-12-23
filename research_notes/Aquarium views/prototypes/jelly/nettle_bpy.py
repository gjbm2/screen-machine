import bpy,numpy as np,sys,math
rng=np.random.default_rng(4)
bpy.ops.wm.read_factory_settings(use_empty=True)
sc=bpy.context.scene; sc.render.engine='CYCLES'; sc.cycles.device='CPU'; sc.render.threads_mode='FIXED'; sc.render.threads=4
sc.cycles.samples=24; sc.cycles.use_denoising=False; sc.cycles.transparent_max_bounces=24
sc.render.resolution_x=960; sc.render.resolution_y=540; sc.view_settings.view_transform='Standard'; sc.render.filepath=sys.argv[-1]
S=lambda c:[((x/255+.055)/1.055)**2.4 if x>10 else x/255/12.92 for x in c]
def mat(name,fn):
    m=bpy.data.materials.new(name); m.use_nodes=True; n=m.node_tree; n.nodes.clear(); fn(n); return m
def mesh(name,V,F,m,col):
    me=bpy.data.meshes.new(name); me.from_pydata([tuple(v) for v in V],[],[tuple(int(i) for i in f) for f in F]); a=me.color_attributes.new('C','FLOAT_COLOR','POINT'); a.data.foreach_set('color',np.asarray(col,np.float32).ravel())
    me.polygons.foreach_set('use_smooth',[True]*len(me.polygons)); o=bpy.data.objects.new(name,me); o.data.materials.append(m); sc.collection.objects.link(o)
def skin(alpha_from_attr,rim):   # colour attr rgb = lit albedo, a = opacity; see-through tints the blue behind
    def f(t):
        N=t.nodes; L=t.links; at=N.new('ShaderNodeVertexColor'); at.layer_name='C'
        d=N.new('ShaderNodeBsdfDiffuse'); tl=N.new('ShaderNodeBsdfTranslucent'); L.new(at.outputs[0],d.inputs[0]); L.new(at.outputs[0],tl.inputs[0])
        m=N.new('ShaderNodeMixShader'); m.inputs[0].default_value=.55; L.new(d.outputs[0],m.inputs[1]); L.new(tl.outputs[0],m.inputs[2])
        g=N.new('ShaderNodeBsdfGlossy'); g.inputs[1].default_value=.35; g.inputs[0].default_value=(.5,.5,.5,1); m1=N.new('ShaderNodeMixShader'); m1.inputs[0].default_value=.05; L.new(m.outputs[0],m1.inputs[1]); L.new(g.outputs[0],m1.inputs[2])
        lw=N.new('ShaderNodeLayerWeight'); lw.inputs[0].default_value=.35; mu=N.new('ShaderNodeMath'); mu.operation='MULTIPLY_ADD'; L.new(lw.outputs[1],mu.inputs[0]); mu.inputs[1].default_value=rim; L.new(at.outputs[1],mu.inputs[2]); mu.use_clamp=True
        tr=N.new('ShaderNodeBsdfTransparent'); m2=N.new('ShaderNodeMixShader'); L.new(mu.outputs[0],m2.inputs[0]); L.new(tr.outputs[0],m2.inputs[1]); L.new(m1.outputs[0],m2.inputs[2])
        o=N.new('ShaderNodeOutputMaterial'); L.new(m2.outputs[0],o.inputs[0])
    return f
BELL=mat('bell',skin(1,.5)); ARM=mat('arm',skin(1,.3)); TEN=mat('ten',skin(1,0))
def grid(nu,nv,wrap):
    i,j=np.meshgrid(np.arange(nv-1),np.arange(nu if wrap else nu-1),indexing='ij'); k=lambda a,b:a*nu+(b%nu); return np.stack([k(i,j),k(i,j+1),k(i+1,j+1),k(i+1,j)],-1).reshape(-1,4)
def rot(ax):  # local +y -> ax
    ax=ax/np.linalg.norm(ax); s=np.cross(ax,[.1,.2,1.]); s/=np.linalg.norm(s); return np.stack([s,ax,np.cross(s,ax)],1)
def jelly(pos,D,tilt,c,bend,z=0):
    R=rot(np.array([math.sin(tilt),-math.cos(tilt),.25*rng.normal()])); r0=D/2; nu,nv=192,60
    u=np.linspace(0,2*np.pi,nu,endpoint=False); s=np.linspace(0,1,nv); ph=rng.uniform(0,6)
    # profile: hemispherical, contracted: margin turned in
    a=s*(1.62+.35*c); rr=np.sin(np.minimum(a,2.2))**.92; yy=np.cos(a)*.86
    U,Sg=np.meshgrid(u,s); lap=np.clip((Sg-.9)/.1,0,1)
    RR=rr[:,None]*(1+.02*np.cos(16*U)*np.clip((Sg-.6)/.4,0,1)+.02*np.sin(3*U+ph)*Sg); YY=yy[:,None]-.07*lap*np.abs(np.cos(16*U))**.5
    P=np.stack([RR*np.cos(U),YY,RR*np.sin(U)],-1).reshape(-1,3)*r0
    star=np.exp(-((((U*16/np.pi/2)%1)-.5)/.16)**2)*np.clip((Sg-.35)/.3,0,1)
    fr=rng.random((nv,nu)); amber=np.array(S((214,128,40))); dark=np.array(S((120,38,20))); 
    w=np.clip(.12+.62*Sg**2.2+.25*star+.10*(fr-.5),0,1)[...,None]; col=amber*(1-w)+dark*w; al=.52+.25*Sg**3+.12*star
    mesh('b',pos+P@R.T,grid(nu,nv,1),BELL,np.concatenate([col,al[...,None]],-1).reshape(-1,4))
    # sub-umbrella
    Q=P.reshape(nv,nu,3).copy(); Q[...,0]*=.86;Q[...,2]*=.86;Q[...,1]=Q[...,1]*.72; mesh('s',pos+Q.reshape(-1,3)@R.T,grid(nu,nv,1),BELL,np.concatenate([col*.8,np.full((nv,nu,1),.3)],-1).reshape(-1,4))
    def line(root,dirn,L,n,k):
        t=np.linspace(0,1,n); up=np.array([bend,1.,0]); d=dirn[None]*(1-np.clip(t*3,0,1))[:,None]+up*np.clip(t*3,0,1)[:,None]
        for q in (1.3,2.9,5.1): d+=k*rng.normal(size=3)*np.sin(q*2*np.pi*t*L/.9+rng.uniform(0,6))[:,None]*np.clip(t*2,0,1)[:,None]
        d/=np.linalg.norm(d,axis=1,keepdims=True); return root+np.concatenate([[np.zeros(3)],np.cumsum(d[:-1]*L/(n-1),0)])
    back=-R[:,1]
    for m in range(4):   # oral arms: two ruffled membranes each
        an=m*np.pi/2+.4; root=pos+R@(np.array([.13*np.cos(an),.30,.13*np.sin(an)])*r0); n=700; C=line(root,back,D*rng.uniform(3,4.6),n,.30); t=np.linspace(0,1,n)
        T=np.gradient(C,axis=0); T/=np.linalg.norm(T,axis=1,keepdims=True); A=np.cross(T,[.3,.1,1]); A/=np.linalg.norm(A,axis=1,keepdims=True); B=np.cross(T,A)
        for side in (0,1,2):
            q0=side*2.1; W=.17*D*(1-t)**.6*(.55+.45*np.sin(23*t+side)*np.sin(9.7*t+1)); nw=9; w=np.linspace(0,1,nw)
            sL=t*n/9.; ruff=np.stack([np.sin(sL*1.0+3*np.sin(sL*.13)+side)*wi**1.5*.9+np.sin(sL*2.7+side*2+2*np.sin(sL*.31))*wi**2.5*.6 for wi in w],1)
            th=q0+6.4*t[:,None]+ruff; V=C[:,None]+(W[:,None]*w)[...,None]*(np.cos(th)[...,None]*A[:,None]+np.sin(th)[...,None]*B[:,None])
            cr=np.array(S((238,205,180))); pk=np.array(S((190,120,95))); g=(w[None]**.7)[...,None]*np.ones((n,1,1)); col=np.concatenate([cr*g+pk*(1-g),(.38+.45*w[None]*np.ones((n,1)))[...,None]],-1)
            mesh('a',V.reshape(-1,3),grid(nw,n,0),ARM,col.reshape(-1,4))
    for m in range(24):
        an=2*np.pi*(m+.5*rng.random())/24; e=np.array([np.cos(an),0,np.sin(an)]); root=pos+R@(np.array([e[0]*rr[-1],yy[-1],e[2]*rr[-1]])*r0); n=160
        C=line(root,(back+.5*(R@e)),D*rng.uniform(1.5,3.2),n,.22); T=np.gradient(C,axis=0); T/=np.linalg.norm(T,axis=1,keepdims=True); A=np.cross(T,[.2,.1,1]);A/=np.linalg.norm(A,axis=1,keepdims=True);B=np.cross(T,A)
        rad=.0011*(1-.7*np.linspace(0,1,n)); k=np.arange(5)*2*np.pi/5; V=C[:,None]+rad[:,None,None]*(np.cos(k)[None,:,None]*A[:,None]+np.sin(k)[None,:,None]*B[:,None])
        mesh('t',V.reshape(-1,3),grid(5,n,1),TEN,np.tile([*S((96,28,30)),.95],(n*5,1)))
# back panel gradient, emissive
def panel(t):
    N=t.nodes;L=t.links; at=N.new('ShaderNodeVertexColor'); at.layer_name='C'; e=N.new('ShaderNodeEmission'); L.new(at.outputs[0],e.inputs[0]); o=N.new('ShaderNodeOutputMaterial'); L.new(e.outputs[0],o.inputs[0])
ny=60; yy=np.linspace(-1.2,1.2,ny); tt=np.clip((yy+.62)/1.24,0,1)[:,None]; c=np.array(S((12,33,149)))*(1-tt)+np.array(S((45,105,222)))*tt; V=[(x,y,-1.6) for y in yy for x in(-2.5,2.5)]
mesh('p',V,grid(2,ny,0),mat('p',panel),np.concatenate([np.repeat(c,2,0),np.ones((2*ny,1))],1))
jelly(np.array([-.30,-.02,-.35]),.24,.12,.25,.10); jelly(np.array([.36,.13,-.55]),.20,-.25,.9,-.15); jelly(np.array([.08,-.27,-.8]),.17,.35,.1,.05); jelly(np.array([.62,-.25,-1.1]),.2,-.1,.5,.1); jelly(np.array([-.68,.2,-1.2]),.19,.3,.7,.0)
for (l,p,e,s,cc) in(('k',(-.5,1.3,.5),26,.8,(1,.93,.85)),('f',(.6,.3,1.6),7,1.2,(.8,.9,1))):
    d=bpy.data.lights.new(l,'AREA'); d.energy=e; d.size=s; d.color=cc; o=bpy.data.objects.new(l,d); o.location=p
    import mathutils; o.rotation_euler=(mathutils.Vector((0,0,-.6))-mathutils.Vector(p)).to_track_quat('-Z','Y').to_euler(); sc.collection.objects.link(o)
w=bpy.data.worlds.new('w'); w.use_nodes=True; w.node_tree.nodes['Background'].inputs[0].default_value=(*S((25,70,190)),1); w.node_tree.nodes['Background'].inputs[1].default_value=.5; sc.world=w
cam=bpy.data.cameras.new('c'); cam.sensor_width=36; cam.lens=36*2.7/1.66; o=bpy.data.objects.new('c',cam); o.location=(0,0,2.7); sc.collection.objects.link(o); sc.camera=o
bpy.ops.render.render(write_still=True)
